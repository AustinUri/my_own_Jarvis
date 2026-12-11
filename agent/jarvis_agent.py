from __future__ import annotations

import json
import re
from functools import cached_property
from pathlib import Path
from typing import Any, Callable

from agent.conversation import ConversationMemory
from agent.policy import RequestPolicy
from agent.provider import OpenAICompatibleProvider, ProviderError
from core.config import AppConfig
from core.capabilities.router import requests_local_episode, workstation_workflow
from core.events import AssistantReply, ToolAction
from llm.brain import Brain as LegacyFallbackBrain
from tools.registry import ToolRegistry
from tools.web_tools import WebAnswer

HEBREW_RE = re.compile(r"[\u0590-\u05FF]")
_JSON_STRING_BODY = r'(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[\da-fA-F]{4}))*'
_GUI_PREVIEW = re.compile(
    rf'^\s*(?:```(?:json)?\s*)?\{{\s*(?:"{_JSON_STRING_BODY}"\s*:\s*"{_JSON_STRING_BODY}"\s*,\s*?)*'
    rf'"(?:gui_text|answer)"\s*:\s*"({_JSON_STRING_BODY})'
)


class JarvisAgent:
    """The conversational agent.

    The provider decides *what* to do. ToolRegistry decides *what it is allowed
    to touch*. RequestPolicy decides whether an action is appropriate for the
    user's wording. This keeps the model intelligent without handing it raw
    shell/computer ownership.
    """

    def __init__(
        self,
        config: AppConfig,
        tools: ToolRegistry,
        log: Callable[[str], None] | None = None,
        conversation_path: Path | None = None,
    ):
        self.config = config
        self.tools = tools
        self.log = log or (lambda _message: None)
        self.memory = ConversationMemory(config.conversation_history_turns, conversation_path)
        self._fallback = LegacyFallbackBrain(config)
        self._provider = self._build_provider()
        self.skill_activity = lambda _activity: None

    def reload_config(self) -> None:
        self.memory.set_max_turns(self.config.conversation_history_turns)
        self._fallback.config = self.config
        self._provider = self._build_provider()

    def clear_memory(self) -> None:
        self.memory.clear()
        self.log("Conversation memory cleared.")

    def detect_language(self, text: str) -> str:
        if self.config.language_mode in {"Hebrew", "English"}:
            return "he" if self.config.language_mode == "Hebrew" else "en"
        return "he" if HEBREW_RE.search(text) else "en"

    def provider_status(self) -> str:
        try:
            models = self._provider.list_models()
            return f"AI server OK. Loaded model(s): {', '.join(models) if models else 'none'}"
        except ProviderError as exc:
            return str(exc)

    @cached_property
    def private_brain(self):
        from agent.private_brain import PrivateBrain
        return PrivateBrain(config=self.config)

    def process_private(self, project: str, user_text: str) -> str:
        """Native authenticated turn, returned directly without shared tool or history callbacks."""
        return self.private_brain.ask(project, user_text)

    def analyze_camera_frame(self, data_url: str, prompt: str) -> str:
        """Analyze one explicitly shared camera frame with the configured VLM.

        The workspace owns camera permission and supplies only the latest frame.
        This method never opens the camera itself.
        """
        question = (prompt or "Describe what is visible in the camera.").strip()
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are JARVIS visual perception. Describe only what is visibly supported by the image. "
                    "Do not identify unknown people by name and do not infer sensitive personal traits. "
                    "Be concise and practical."
                ),
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": question},
                    {"type": "image_url", "image_url": {"url": data_url, "detail": "low"}},
                ],
            },
        ]
        message = self._provider.chat(messages=messages, tools=None, temperature=0.15)
        content = str(message.get("content") or "").strip()
        if not content:
            raise ProviderError("The vision model returned an empty response.")
        return content

    def process(self, user_text: str, *, workstation: bool = True, voice: bool = False, on_start=None, on_preview=None) -> AssistantReply:
        turn = self.memory.start(user_text)
        if on_start:
            on_start()
        preview = (lambda value: on_preview(turn, value)) if on_preview else None
        reply = self._process(user_text, workstation=workstation, on_preview=preview, voice=voice)
        self.memory.finish(turn, reply.gui_text)
        return reply

    def _process(self, user_text: str, *, workstation: bool, on_preview, voice: bool = False) -> AssistantReply:
        language = self.detect_language(user_text)
        workflow = workstation_workflow(user_text) if workstation and isinstance(self.tools, ToolRegistry) else None
        local_episode = requests_local_episode(user_text)
        if voice and (workflow or local_episode):
            return self._voice_confirmation(user_text, language)
        if workflow:
            from core.capabilities.orchestration import run

            try:
                result = run(self.tools.base_dir, workflow, user_text, self.skill_activity, config=self.config,
                             resume=user_text.strip().split()[-1] if workflow == 'workflow-retry' else None)
            except (OSError, ValueError) as exc:
                return AssistantReply(user_language=language, intent=workflow, gui_text=str(exc),
                                      spoken_text='The workflow could not start.', raw_user_text=user_text)
            if result['status'] == 'passed':
                spoken = 'התוצר מוכן לבדיקה.' if language == 'he' else 'Your deliverable is ready for review.'
                text = f"{spoken}\n{result['output']}"
            else:
                spoken = 'המשימה נעצרה.' if language == 'he' else 'The workflow stopped.'
                text = f"{spoken}\n{result['error']}"
            text += f"\nTrace: {result['trace_path']}"
            return AssistantReply(user_language=language, intent=workflow, gui_text=text, spoken_text=spoken,
                                  raw_user_text=user_text, tool_trace=[step['adapter'] for step in result['steps']])
        if local_episode:
            return self._local_episode(user_text, language)
        policy = RequestPolicy.from_text(user_text, voice=voice)
        try:
            return self._run_agent_loop(user_text, language, policy, on_preview)
        except ProviderError as exc:
            if on_preview:
                on_preview('')
            self.log(f"AI provider unavailable; degraded local fallback used. {exc}")
            return self._run_fallback(user_text, language, policy)

    @staticmethod
    def _voice_confirmation(user_text: str, language: str) -> AssistantReply:
        spoken = "הקלד את הבקשה ב-JARVIS כדי לאשר את הפעולה." if language == "he" else RequestPolicy.voice_denial
        return AssistantReply(user_language=language, intent="voice-confirmation", gui_text=spoken,
                              spoken_text=spoken, raw_user_text=user_text)

    def _local_episode(self, user_text: str, language: str) -> AssistantReply:
        from subprocess import SubprocessError
        try:
            from core.capabilities.youtube_autopilot.skill_runtime import execute
            result = execute("create-draft", root=self.tools.base_dir / "var" / "youtube_autopilot",
                             backend="auto", render=True)
            if result["state"] == "render_rejected":
                raise ValueError(result["render"]["mechanical_qa_error"])
            spoken = "הפרק מוכן לצפייה." if language == "he" else "Your episode is ready to review."
            text = f'{spoken}\n{result["title"]}\n{result["render"]["video"]}'
        except (ImportError, OSError, ValueError, RuntimeError, SubprocessError) as exc:
            spoken = "הפקת הפרק נעצרה." if language == "he" else "Episode production stopped."
            text = f"{spoken}\n{exc}"
        return AssistantReply(user_language=language, intent="youtube-video-factory", gui_text=text,
                              spoken_text=spoken, raw_user_text=user_text, tool_trace=["youtube-video-factory"])

    def _build_provider(self) -> OpenAICompatibleProvider:
        return OpenAICompatibleProvider(
            base_url=self.config.ai_base_url,
            model=self.config.ai_model_name,
            api_key=self.config.ai_api_key,
            timeout=float(self.config.ai_timeout_seconds),
        )

    def _run_agent_loop(self, user_text: str, language: str, policy: RequestPolicy, on_preview=None) -> AssistantReply:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self._system_prompt(language)},
            *self.memory.snapshot(),
            {"role": "user", "content": user_text},
        ]
        tools = self.tools.definitions()
        tool_trace: list[str] = []

        max_rounds = max(1, min(10, int(self.config.ai_max_tool_rounds)))
        self.log("Agent: reasoning started.")
        for _round in range(max_rounds):
            self.log(f"Agent: model round {_round + 1} of {max_rounds}.")
            assistant_message = self._provider.chat(
                messages=messages,
                tools=tools,
                temperature=float(self.config.ai_temperature),
                **({"on_content": lambda raw: on_preview(self._preview_gui_text(raw))} if on_preview else {}),
            )
            calls = assistant_message.get("tool_calls") or []
            if calls:
                if on_preview:
                    on_preview('')
                messages.append(self._assistant_message_for_history(assistant_message))
                for call in calls:
                    tool_call_id, name, args = self._parse_tool_call(call)
                    allowed, reason = policy.authorize(name, self.config.auto_open_explicit_only)
                    if allowed:
                        arg_preview = json.dumps(args, ensure_ascii=False, default=str)[:360] if args else ""
                        self.log(f"Tool requested: {name}{' ' + arg_preview if arg_preview else ''}")
                        result = self.tools.run(ToolAction(name=name, args=args))
                        model_result = self.tools.result_for_model(result)
                        tool_trace.append(name)
                        if isinstance(result, WebAnswer):
                            self.log(f"Tool completed: {name} via {result.provider}")
                        else:
                            self.log(f"Tool completed: {name}")
                    else:
                        model_result = f"TOOL DENIED BY POLICY: {reason}"
                        tool_trace.append(f"{name} (denied)")
                        self.log(f"Tool denied: {name} — {reason}")
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call_id,
                            "content": model_result,
                        }
                    )
                continue

            content = str(assistant_message.get("content") or "").strip()
            if not content:
                raise ProviderError("The model returned neither a reply nor a tool call.")
            self.log("Agent: final response ready.")
            parsed = self._parse_final_response(content, language)
            return AssistantReply(
                user_language=language,
                intent=parsed["intent"],
                gui_text=self._ensure_address(parsed["gui_text"], language),
                spoken_text=self._ensure_address(parsed["spoken_text"], "en"),
                raw_user_text=user_text,
                tool_trace=tool_trace,
                provider=self.config.ai_provider,
            )

        raise ProviderError("Jarvis reached the maximum tool-call rounds without a final answer.")

    def _run_fallback(self, user_text: str, language: str, policy: RequestPolicy | None = None) -> AssistantReply:
        personal = self._fallback._personal_domain_reply(user_text, language)
        base = personal or self._fallback._fallback_reply(user_text, language)
        if base.tool is None:
            return self._fallback._apply_personality(base)
        if policy is not None and policy.voice and not policy.authorize(base.tool.name)[0]:
            return self._voice_confirmation(user_text, language)
        result = self.tools.run(base.tool)
        if isinstance(result, WebAnswer):
            gui = result.to_gui_text()
            spoken = result.spoken_text
        else:
            gui = str(result)
            spoken = str(result)[:220] if result else "Done."
        reply = AssistantReply(
            user_language=language,
            intent=base.intent,
            gui_text=gui,
            spoken_text=spoken,
            raw_user_text=user_text,
            tool_trace=[base.tool.name],
            provider="degraded fallback",
        )
        return self._fallback._apply_personality(reply)

    def _system_prompt(self, language: str) -> str:
        address = (self.config.address_name or "sir").strip()
        tone = self.config.tone_mode.lower()
        verbosity = self.config.verbosity_mode.lower()
        requested_language = "Hebrew" if language == "he" else "English"
        return (
            "You are JARVIS, the user's private desktop AI assistant. You are an agent, not a command matcher. "
            "Understand the user's intent from normal language and prior conversation. Resolve pronouns and follow-ups from the chat history. "
            f"Your tone is {tone}; address the user as '{address}' naturally. Keep answers {verbosity}. "
            f"Reply in {requested_language} in gui_text. spoken_text should be a short natural English voice reply for the current TTS setup. "
            "Use tools when they are actually needed. Mentioning a topic must NEVER cause an app/site to open. "
            "Only open, close, show, launch, navigate, lock, or otherwise change the user's UI when the user explicitly asks for that action. "
            "If an app/site could help but was not requested, offer it briefly instead of opening it. "
            "Use answer_web_question for public facts/current information that benefit from internet research. "
            "Use get_weather for weather instead of generic web search whenever possible. "
            "Use calendar_list_events for the user's personal schedule and calendar_status/calendar_connect for Google Calendar access; never replace personal calendar data with public web search. "
            "Use get_daily_briefing when the user asks for their briefing, what they missed, today's update, sports/news roundup, or a refresh of the daily intelligence feed. "
            "Use f1_next_lesson when the user asks to learn something new about Formula 1, and teach from that progression instead of repeating the same basics. "
            "For mechanical-engineering study, use engineering_course_status, engineering_course_sync, and engineering_lesson. The course source is the user's public AustinUri/home-mech-engin repository synchronized locally with Git; teach from that source using the existing local LM Studio model and do not require cloud AI API keys. When engineering_lesson returns context, explain it as an instructor with equations, units, assumptions, a worked example, and a check-for-understanding question. "
            "For exhaustive, historical, list, range, season, tournament, or 'all/since/from/back to YEAR' requests, use answer_web_question and fulfill the whole requested range from the returned evidence. Do not silently shorten the request to a few examples. If evidence is incomplete, say exactly which portion you could not verify. "
            "Never substitute public web search for private data such as the user's schedule, calendar, inbox, private messages, or reminders. "
            "When answer_web_question returns sources, synthesize the evidence into a clean answer or table; never dump raw evidence/HTML. Include a short Sources section in gui_text, but do not read URLs aloud in spoken_text. "
            "The JARVIS workspace itself is controllable through ui_show_panel, ui_hide_panel, ui_switch_workspace, ui_open_surface, and ui_hololab_config. Custom saved workspace names are valid. In v29, normal websites open in the isolated native Surface pane inside the same JARVIS window; do not use the old screenshot-stream model. Opening a website must not silently change the user's selected workspace. Only use an external/default browser when the user explicitly asks for one. Do not force games or sensitive desktop apps into Surface. When the user asks to create or modify a HoloLab prototype, use ui_hololab_config with the requested shape, material, and dimensions. Use UI tools only when the user explicitly asks to change what the interface shows. "
            "Coding JARVIS is local-first and assisted by default. For code work, first use coding_status/coding_prepare_workspace, then coding_search and coding_read_file to understand the problem. Apply code only with coding_apply_patch in the isolated jarvis-v29-dev clone, run coding_run_checks, inspect coding_diff, and commit only when explicitly requested. Never modify the currently running stable JARVIS folder and never claim a patch passed unless the check tool says it did. "
            "For phone calls, v29.2 supports normal Android cellular dial/handoff. A spoken request such as 'call Mum' is just as explicit as a typed request. Use phone_call_contact directly for an explicit named-contact call; that tool performs lookup and duplicate-number cleanup itself and will ask only when genuinely different numbers remain. phone_find_contact is for lookup-only requests. phone_call_contact and phone_call_number require an explicit user request. call_agent_prepare may prepare the disclosure/message, but do not claim that v29.2 can inject synthesized AI audio into a normal SIM call. "
            "Use phone_call_history when the user asks about recent calls. Call-history metadata never means call audio was recorded. "
            "For WhatsApp, when the user explicitly asks to WhatsApp/message a named contact and supplies the message, use phone_whatsapp_contact. It resolves the contact with the same duplicate-safe phone normalization, then opens WhatsApp on the Samsung with the text pre-filled. V29.2 does NOT press WhatsApp Send automatically; accurately say the message is prepared and awaiting the user's tap, not that it was delivered. Spoken phone Tap-to-Talk requests and typed requests use the same tools. "
            "When the user explicitly asks what you can see, whether you can see them, or asks you to inspect the enabled camera, call analyze_camera. Never claim camera vision without that tool result. "
            "If a capability is unavailable, say so plainly rather than inventing access. "
            "You have no raw shell access. Use only the provided tools. "
            "After all required tool calls finish, return ONLY a compact JSON object with keys intent, gui_text, spoken_text. "
            "Do not put markdown fences around the JSON."
        )

    @staticmethod
    def _assistant_message_for_history(message: dict[str, Any]) -> dict[str, Any]:
        kept: dict[str, Any] = {"role": "assistant"}
        if message.get("content") is not None:
            kept["content"] = message.get("content")
        if message.get("tool_calls"):
            kept["tool_calls"] = message.get("tool_calls")
        return kept

    @staticmethod
    def _parse_tool_call(call: Any) -> tuple[str, str, dict[str, Any]]:
        if not isinstance(call, dict):
            raise ProviderError(f"Invalid tool call: {call!r}")
        tool_call_id = str(call.get("id") or "tool_call")
        function = call.get("function") or {}
        name = str(function.get("name") or "").strip()
        if not name:
            raise ProviderError("Model requested a tool without a name.")
        raw_args = function.get("arguments", {})
        if isinstance(raw_args, str):
            try:
                args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError:
                args = {}
        elif isinstance(raw_args, dict):
            args = raw_args
        else:
            args = {}
        return tool_call_id, name, args

    def _parse_final_response(self, content: str, language: str) -> dict[str, str]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError:
            gui = cleaned
            return {"intent": "chat", "gui_text": gui, "spoken_text": self._spoken_from_gui(gui)}
        if not isinstance(payload, dict):
            gui = cleaned
            return {"intent": "chat", "gui_text": gui, "spoken_text": self._spoken_from_gui(gui)}
        gui = str(payload.get("gui_text") or payload.get("answer") or "").strip()
        spoken = str(payload.get("spoken_text") or "").strip() or self._spoken_from_gui(gui)
        intent = str(payload.get("intent") or "chat").strip()
        if not gui:
            gui = "I completed that." if language == "en" else "סיימתי את זה."
        return {"intent": intent, "gui_text": gui, "spoken_text": spoken}

    @staticmethod
    def _preview_gui_text(content: str) -> str:
        match = _GUI_PREVIEW.match(content)
        if not match:
            return ""
        return json.loads('"' + match[1] + '"').encode("utf-8", errors="ignore").decode("utf-8")

    @staticmethod
    def _spoken_from_gui(gui: str) -> str:
        text = re.sub(r"\n+Sources:.*$", "", gui, flags=re.IGNORECASE | re.DOTALL).strip()
        text = re.sub(r"\s+", " ", text)
        return text[:240] if text else "Done."

    def _ensure_address(self, text: str, language: str) -> str:
        if self.config.tone_mode != "Respectful":
            return text
        address = (self.config.address_name or "sir").strip()
        if not address or text.lower().startswith(address.lower()):
            return text
        prefix = address.capitalize() if language == "en" else address
        return f"{prefix}, {text}"
