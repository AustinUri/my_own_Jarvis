import unittest
from threading import Event
from pathlib import Path
from unittest.mock import Mock

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from core.config import AppConfig
from workspace.server import WorkspaceServer


class WorkspaceCommandChannelTests(unittest.TestCase):
    origin = "http://127.0.0.1:18931"
    socket_url = "ws://127.0.0.1:18931/ws"

    def setUp(self):
        self.commands = Mock()
        self.profiles = Mock()
        self.profiles.save.return_value = {"ok": True}
        self.server = WorkspaceServer(
            base_dir=Path(__file__).resolve().parents[1],
            config=AppConfig(),
            command_handler=self.commands,
            snapshot_provider=lambda: {"ready": True},
            profile_store=self.profiles,
            port=18931,
        )
        self.client = TestClient(self.server.app, base_url=self.origin)
        self.addCleanup(self.client.close)

    def test_dashboard_load_and_same_origin_profile_update(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/api/snapshot").json(), {"ready": True})
        self.assertEqual(self.client.post("/api/profiles/Test", json={}, headers={"Origin": self.origin}).status_code, 200)
        self.profiles.save.assert_called_once_with("Test", {})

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
