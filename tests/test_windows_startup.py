import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import websockets

from cloud_client import monitoring, windows_device
from core import windows_startup


class WindowsSupervisorTests(unittest.TestCase):
    def test_desktop_opens_and_crashes_restart_but_clean_exit_stops(self):
        failed, closed = Mock(pid=12), Mock(pid=13)
        failed.wait.return_value = 1
        closed.wait.return_value = 0
        with (patch.object(windows_startup, "startup_log"),
              patch.object(windows_startup.subprocess, "Popen", side_effect=[failed, closed]) as start,
              patch.object(windows_startup.time, "sleep") as sleep):
            self.assertEqual(windows_startup.supervise("desktop"), 0)
        self.assertEqual(start.call_count, 2)
        for launch in start.call_args_list:
            self.assertEqual(launch.args[0][1:], ["-m", "main"])
        sleep.assert_called_once_with(10)


class WindowsWorkerRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def test_scoped_worker_credential_leaves_existing_clients_untouched(self):
        with TemporaryDirectory() as folder:
            legacy = Path(folder) / 'cloud.token'
            legacy.write_text('fixture-bootstrap', encoding='utf-8')
            with patch.object(windows_device, 'TOKEN_FILE', legacy):
                self.assertEqual(windows_device.load_token(), 'fixture-bootstrap')
                legacy.with_name('cloud-worker.token').write_text('fixture-paired', encoding='utf-8')
                self.assertEqual(windows_device.load_token(), 'fixture-paired')
            self.assertEqual(legacy.read_text(encoding='utf-8'), 'fixture-bootstrap')

    def test_monitoring_launch_override_respects_explicit_opt_out(self):
        for setting in ('0', '1'):
            with patch.dict(os.environ, {'JARVIS_MONITOR_PUBLISH': setting}):
                self.assertEqual(monitoring.publishing_enabled(), setting == '1')

    async def test_worker_reconnects_to_same_port_after_listener_failure(self):
        first, restored, unavailable = asyncio.Event(), asyncio.Event(), asyncio.Event()
        log = Mock()
        log.warning.side_effect = lambda message, *_: unavailable.set() if "unavailable" in message else None
        log.info.side_effect = lambda *_: (first if log.info.call_count == 1 else restored).set()

        async def accept(websocket):
            await websocket.send(json.dumps({"type": "welcome", "device_id": windows_device.DEVICE_ID}))
            await websocket.wait_closed()

        server = await websockets.serve(accept, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        with (patch.object(windows_device, "load_token", return_value="synthetic-fixture"),
              patch.dict(os.environ, {"JARVIS_MONITOR_PUBLISH": "0"})):
            worker = asyncio.create_task(windows_device.run(url=f"ws://127.0.0.1:{port}",
                                                             retry_seconds=0.05, log=log))
            try:
                await asyncio.wait_for(first.wait(), timeout=4)
                server.close()
                await server.wait_closed()
                await asyncio.wait_for(unavailable.wait(), timeout=4)
                async with websockets.serve(accept, "127.0.0.1", port):
                    await asyncio.wait_for(restored.wait(), timeout=4)
                    self.assertEqual(log.info.call_count, 2)
            finally:
                server.close()
                await server.wait_closed()
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
