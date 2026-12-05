import asyncio
import json
import os
import unittest
from unittest.mock import Mock, patch

import websockets

from cloud_client import windows_device


class WindowsWorkerRecoveryTests(unittest.IsolatedAsyncioTestCase):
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
