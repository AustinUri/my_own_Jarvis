import unittest
from threading import Event
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from core.config import AppConfig
from workspace.server import WorkspaceServer


class WorkspaceCommandChannelTests(unittest.TestCase):
    origin = "http://127.0.0.1:18931"
    socket_url = "ws://127.0.0.1:18931/ws"

    def setUp(self):
        self.commands = Mock()
        self.open_workspace = Mock()
        self.profiles = Mock()
        self.profiles.save.return_value = {"ok": True}
        self.server = WorkspaceServer(
            base_dir=Path(__file__).resolve().parents[1],
            config=AppConfig(),
            command_handler=self.commands,
            snapshot_provider=lambda: {"ready": True},
            profile_store=self.profiles,
            port=18931,
            on_open_workspace=self.open_workspace,
        )
        self.client = TestClient(self.server.app, base_url=self.origin)
        self.addCleanup(self.client.close)

    def test_dashboard_load_and_same_origin_profile_update(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/api/snapshot").json(), {"ready": True})
        self.assertEqual(self.client.post("/api/profiles/Test", json={}, headers={"Origin": self.origin}).status_code, 200)
        self.profiles.save.assert_called_once_with("Test", {})

    def test_native_activation_requires_loopback_and_expected_origin(self):
        with TestClient(self.server.app, base_url=self.origin, client=('127.0.0.1', 49152)) as local:
            self.assertEqual(local.post("/api/open-workspace").status_code, 403)
            headers = {"Origin": self.origin}
            self.assertEqual(self.client.post("/api/open-workspace", headers=headers).status_code, 403)
            self.open_workspace.assert_not_called()
            self.assertEqual(local.post("/api/open-workspace", headers=headers).status_code, 204)
            self.open_workspace.assert_called_once_with()

    def test_command_socket_requires_expected_host_and_origin(self):
        for headers in ({}, {"Origin": "null"}, {"Origin": self.origin, "Host": "localhost:18931"}):
            with self.subTest(headers=headers), self.assertRaises(WebSocketDisconnect):
                with self.client.websocket_connect(self.socket_url, headers=headers):
                    self.fail("Dashboard accepted an invalid handshake")
        self.commands.assert_not_called()

    def test_accepted_command_socket_dispatches_only_objects(self):
        dispatched = Event()
        self.commands.side_effect = lambda _: dispatched.set()
        with self.client.websocket_connect(self.socket_url, headers={"Origin": self.origin}) as socket:
            self.assertEqual(socket.receive_json(), {"type": "snapshot", "payload": {"ready": True}})
            socket.send_json(["placeholder"])
            socket.send_json({"type": "synthetic"})
            self.assertTrue(dispatched.wait(2))
        self.commands.assert_called_once_with({"type": "synthetic"})

    def test_profile_mutation_requires_same_origin_and_http_host_is_pinned(self):
        self.assertEqual(self.client.post("/api/profiles/Test", json={}).status_code, 403)
        self.assertEqual(self.client.get("/api/health", headers={"Host": "localhost:18931"}).status_code, 403)
        self.profiles.save.assert_not_called()

    def test_voice_commands_are_scoped_to_the_socket_and_disconnect_cancels(self):
        dispatched = Event()
        self.commands.side_effect = lambda _: dispatched.set()
        with self.client.websocket_connect(self.socket_url, headers={"Origin": self.origin}) as socket:
            socket.receive_json()
            socket.send_json({"action": "voice_button", "source": "keyboard", "payload": {"phase": "press"}})
            self.assertTrue(dispatched.wait(2))
        press, cancel = [args[0] for args, _ in self.commands.call_args_list]
        self.assertTrue(press["source"].startswith("workspace:"))
        self.assertEqual(cancel, {**press, "phase": "cancel"})

    def test_listing_download_preserves_binary_and_requires_local_same_origin(self):
        with TestClient(self.server.app, base_url=self.origin, client=('127.0.0.1', 49152)) as local:
            action = {'business': 'alpha', 'listing_export': 'a'*32}
            with patch('workspace.management_client.request', return_value=(200, b'PK\x03\x04fixture')) as upstream:
                rejected = local.post('/api/management', json=action, headers={'Origin': 'http://foreign.test'})
                self.assertEqual(rejected.status_code, 403)
                upstream.assert_not_called()
                response = local.post('/api/management', json=action, headers={'Origin': self.origin})
                upstream.assert_called_once_with(action)
                self.assertEqual(response.content, b'PK\x03\x04fixture')
                self.assertEqual(response.headers['Content-Type'], 'application/zip')
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
                self.assertIn('attachment', response.headers['Content-Disposition'])
