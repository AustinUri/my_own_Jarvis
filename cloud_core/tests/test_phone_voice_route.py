import os
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from cloud_core.app import main, reasoning
from cloud_core.app import reasoning_router


class PhoneVoiceRouteTests(unittest.TestCase):
    def test_voice_invitation_uses_authenticated_phone_device_bus(self):
        expected = {"ok": True, "state": "notification_posted", "expires_in_seconds": 60}
        body = {"job_type": "phone.jarvis_voice_invite", "timeout_seconds": 8}
        url = "/api/v1/devices/test-phone/jobs"
        with (
            TestClient(main.app) as client,
            patch.dict(os.environ, {"JARVIS_BOOTSTRAP_TOKEN": "synthetic-auth"}),
            patch.object(main.device_manager, "is_connected", return_value=True),
            patch.object(main.device_manager, "request", new_callable=AsyncMock) as dispatch,
        ):
            dispatch.return_value = expected
            self.assertEqual(client.post(url, json=body).status_code, 401)
            dispatch.assert_not_awaited()
            result = client.post(url, json=body, headers={"Authorization": "Bearer synthetic-auth"})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json(), expected)
            dispatch.assert_awaited_once_with(device_id="test-phone",
                    job_type="phone.jarvis_voice_invite", payload={}, timeout=8.0)

    def test_bilingual_voice_turns_use_oracle_and_existing_memory(self):
        memory = main.memory_store
        exchanges = [("What is the next step?", "Check the schedule."),
                     ("מה הצעד הבא?", "בדוק את לוח הזמנים.")]
        with (
            TestClient(main.app) as client,
            patch.object(main, "validate_device_token", return_value=True) as auth,
            patch.object(main, "try_handle_phone_action", new_callable=AsyncMock) as phone,
            patch.object(main, "try_handle_claude_skill", new_callable=AsyncMock) as claude,
            patch.object(memory, "process_user_text", return_value={}),
            patch.object(memory, "record_turn") as record,
            patch.object(memory, "context_for", return_value={"prompt": "Synthetic memory"}) as context,
            patch.object(reasoning_router.device_manager, "request", new_callable=AsyncMock) as windows,
            patch.object(reasoning_router, "cloud_reasoning_chat", new_callable=AsyncMock) as oracle,
        ):
            phone.return_value = claude.return_value = None
            oracle.side_effect = [{"ok": True, "text": answer} for _, answer in exchanges]
            for transcript, answer in exchanges:
                response = client.post("/api/v1/device/test-phone/assistant/chat", json={
                    "text": transcript, "route": "oracle", "deep": False,
                    "memory_scope": "primary", "use_memory": True, "max_tokens": 240,
                })
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["route"], "oracle")
                self.assertEqual(response.json()["text"], answer)
            self.assertEqual(auth.call_count, 2)
            self.assertEqual(context.call_count, 2)
            self.assertEqual(record.call_count, 4)
            self.assertEqual([call.kwargs["text"] for call in oracle.await_args_list],
                             [text for text, _ in exchanges])
            windows.assert_not_awaited()


class VoiceFinalAnswerTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_length_finished_answer_retries_inference_only(self):
        with patch.object(reasoning, "_request_json", side_effect=[
            {"choices": [{"finish_reason": "length", "message": {"reasoning_content": "synthetic"}}]},
            {"choices": [{"finish_reason": "stop", "message": {"content": "שלום"}}]},
        ]) as request:
            reply = await reasoning.cloud_reasoning_chat("שלום", max_tokens=420)
        self.assertEqual(reply["text"], "שלום")
        self.assertEqual([call.args[1]["max_tokens"] for call in request.call_args_list], [420, 768])
        self.assertEqual(request.call_args.args[1]["chat_template_kwargs"], {"enable_thinking": False})
