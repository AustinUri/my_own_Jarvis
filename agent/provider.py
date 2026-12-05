from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlsplit

from core.gaming_mode import gaming_reason, is_local_endpoint


class ProviderError(RuntimeError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Hard process-wide ceiling for expensive local generations. Even when future
# specialist agents fan out, v27 never allows more than two LM Studio chat
# requests to generate at the same time.
_LOCAL_LLM_SLOTS = threading.BoundedSemaphore(2)


@dataclass(slots=True)
class OpenAICompatibleProvider:
    base_url: str
    model: str
    api_key: str = "lm-studio"
    timeout: float = 60.0

    @property
    def label(self) -> str:
        return "LM Studio / OpenAI-compatible"

    def _endpoint(self, path: str) -> str:
        return self.base_url.rstrip("/") + "/" + path.lstrip("/")

    def list_models(self) -> list[str]:
        req = urllib.request.Request(self._endpoint("models"), headers=self._headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=min(self.timeout, 8.0)) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise ProviderError(f"AI server is not reachable at {self.base_url}: {exc}") from exc
        items = payload.get("data", []) if isinstance(payload, dict) else []
        return [str(item.get("id")) for item in items if isinstance(item, dict) and item.get("id")]

    def resolve_model(self, *, strict: bool = False) -> str:
        configured = (self.model or "").strip()
        models = self.list_models()
        if strict:
            if not configured or configured.lower() == "auto" or configured not in models:
                raise ProviderError("The explicitly selected model is not available.")
            return configured
        if configured and configured.lower() != "auto":
            if configured in models or not models:
                return configured
            # A custom identifier can be loaded after Jarvis has already started.
            # Prefer an exact configured ID, but if it is absent and only one model is
            # served, use that one instead of failing pointlessly.
            if len(models) == 1:
                return models[0]
            raise ProviderError(
                f"Configured model '{configured}' is not loaded in LM Studio. Loaded models: {', '.join(models) or 'none'}."
            )
        if not models:
            raise ProviderError("LM Studio is reachable, but no model is loaded.")
        return models[0]

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.35,
        max_tokens: int | None = None,
        *,
        use_oracle_memory: bool = True,
        strict_model: bool = False,
        response_format: dict[str, Any] | None = None,
        on_content: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        def check_gaming_mode() -> None:
            if is_local_endpoint(self.base_url):
                reason = gaming_reason()
                if reason:
                    raise ProviderError(reason + " Local AI is paused; retry after gaming.")

        check_gaming_mode()
        model = self.resolve_model(strict=True) if strict_model else self.resolve_model()

        # V30 Phase 1: local Windows reasoning reads the same canonical Oracle
        # memory as Samsung.  This is deliberately fail-open: if Oracle is
        # unreachable, LM Studio continues with the original messages.
        augmented_messages = messages
        direct_memory_hit = False
        if use_oracle_memory:
            try:
                from cloud_client.memory_context import prepare_messages_with_oracle_memory

                augmented_messages, direct_memory_hit = prepare_messages_with_oracle_memory(messages)
            except Exception:
                augmented_messages = messages
                direct_memory_hit = False

        payload: dict[str, Any] = {
            "model": model,
            "messages": augmented_messages,
            "temperature": float(temperature),
            "stream": on_content is not None,
        }

        if max_tokens is not None:
            payload["max_tokens"] = int(max_tokens)
        if response_format is not None:
            payload["response_format"] = response_format
        # A private recall question with a verified relevant Oracle-memory hit
        # must be answered from memory, not accidentally routed to web search.
        # All normal requests retain the full existing tool set.
        effective_tools = None if direct_memory_hit else tools
        if effective_tools:
            payload["tools"] = effective_tools
            payload["tool_choice"] = "auto"

        def post(callback):
            req = urllib.request.Request(
                self._endpoint("chat/completions"),
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers=self._headers(),
                method="POST",
            )
            return self._post(req, check_gaming_mode, on_content=callback)

        try:
            raw = post(on_content)
        except _StreamingUnsupported:
            payload["stream"] = False
            raw = post(None)

        try:
            message = raw["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"AI server returned an unexpected response: {raw!r}") from exc
        if not isinstance(message, dict):
            raise ProviderError("AI server returned an invalid assistant message.")
        return message

    def chat_without_reasoning(self, prompt: str, *, max_tokens: int = 256) -> dict[str, Any]:
        """Explicit LM Studio native fast path; no tools, memory or saved chat."""
        base = urlsplit(self.base_url)
        if (base.scheme not in ("http", "https") or not is_local_endpoint(self.base_url)
                or base.username or base.password or base.query or base.fragment
                or base.path not in ("", "/", "/v1", "/v1/")):
            raise ProviderError("Native LM Studio chat requires a loopback endpoint.")

        def check_gaming_mode() -> None:
            reason = gaming_reason()
            if reason:
                raise ProviderError(reason + " Local AI is paused; retry after gaming.")

        check_gaming_mode()
        model = self.resolve_model(strict=True)
        payload = {"model": model, "input": prompt, "reasoning": "off",
                   "max_output_tokens": int(max_tokens), "temperature": 0,
                   "store": False, "stream": False}
        req = urllib.request.Request(
            f"{base.scheme}://{base.netloc}/api/v1/chat",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=self._headers(), method="POST")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        raw = self._post(req, check_gaming_mode, opener=opener.open)
        if not isinstance(raw, dict) or not isinstance(raw.get("output"), list):
            raise ProviderError("Invalid native LM Studio response.")
        items = raw["output"]
        content = "".join(item["content"] for item in items
                          if isinstance(item, dict) and item.get("type") == "message"
                          and isinstance(item.get("content"), str))
        if not content.strip():
            raise ProviderError("Native LM Studio returned no final message.")
        stats = raw.get("stats") or {}
        usage = {k: stats[k] for k in ("input_tokens", "total_output_tokens", "reasoning_output_tokens")
                 if isinstance(stats.get(k), int)}
        return {"content": content, **({"usage": usage} if usage else {})}

    def _post(self, req, check_gaming_mode, *, opener=None, on_content=None) -> dict[str, Any]:
        acquired = _LOCAL_LLM_SLOTS.acquire(timeout=max(5.0, min(float(self.timeout), 60.0)))
        if not acquired:
            raise ProviderError("Local AI concurrency guard is busy; try again in a moment.")
        try:
            try:
                check_gaming_mode()
                with (opener or urllib.request.urlopen)(req, timeout=self.timeout) as response:
                    if on_content and response.headers.get_content_type() == "text/event-stream":
                        return {"choices": [{"message": _stream_message(response, on_content)}]}
                    return json.loads(response.read().decode("utf-8"))
            finally:
                _LOCAL_LLM_SLOTS.release()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:800]
            except Exception:
                pass
            if (on_content and exc.code in {400, 422, 501} and "stream" in detail.lower()
                    and any(term in detail.lower() for term in ("unsupported", "not support", "not permitted"))):
                raise _StreamingUnsupported from exc
            raise ProviderError(f"AI server returned HTTP {exc.code}. {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ProviderError(f"AI request failed: {exc}") from exc

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers


class _StreamingUnsupported(ProviderError):
    pass


def _stream_message(response, on_content):
    content = ""
    tools = {}
    last_preview = 0.0
    finished = False
    for line in response:
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            finished = True
            break
        event = json.loads(data)
        if event.get("error"):
            raise ProviderError("AI stream returned an error.")
        choices = event.get("choices") or []
        if not choices:
            continue
        choice = choices[0]
        delta = choice.get("delta") or {}
        finished = choice.get("finish_reason") is not None or finished
        for fragment in delta.get("tool_calls") or []:
            call = tools.setdefault(fragment["index"], {"id": "", "type": "function",
                                                       "function": {"name": "", "arguments": ""}})
            call["id"] += fragment.get("id") or ""
            function = fragment.get("function") or {}
            call["function"]["name"] += function.get("name") or ""
            call["function"]["arguments"] += function.get("arguments") or ""
        token = delta.get("content")
        if isinstance(token, str):
            content += token
            now = time.monotonic()
            if not tools and now - last_preview >= 0.05:
                on_content(content)
                last_preview = now
    if not finished:
        raise ProviderError("AI stream ended before the response was complete.")
    message = {"content": content}
    if tools:
        message["tool_calls"] = [tools[index] for index in sorted(tools)]
    return message
