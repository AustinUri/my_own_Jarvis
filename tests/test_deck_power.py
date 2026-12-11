import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from cloud_client import windows_power
from cloud_core.app import command_deck, main


BALANCED = '381b4222-f694-41f0-9685-ff5bb260df2e'
PERFORMANCE = '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'


class DeckPowerTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.receipt = Path(directory) / 'prior-plan.txt'
        self.active = BALANCED
        self.installed = {BALANCED, windows_power.SAVER}
        self.call = self.enterContext(patch.object(windows_power, '_powercfg', side_effect=self.powercfg))

    def powercfg(self, command, *args):
        if command == '/getactivescheme':
            return self.active
        if command == '/list':
            return '\n'.join(self.installed)
        self.assertEqual(command, '/setactive')
        self.active = args[0]
        return ''

    def test_entry_preserves_the_prior_plan_across_replays(self):
        self.assertEqual(self.apply('enter')['power'], 'managed')
        self.assertEqual(self.apply('enter')['power'], 'managed')
        self.assertEqual(self.receipt.read_text(), BALANCED)
        self.assertEqual(self.apply('exit')['power'], 'restored')
        self.assertEqual(self.active, BALANCED)
        self.assertFalse(self.receipt.exists())

    def test_restore_respects_a_change_made_outside_jarvis(self):
        self.apply('enter')
        self.active = PERFORMANCE
        self.assertEqual(self.apply('status')['power'], 'changed')
        self.assertEqual(self.apply('exit')['power'], 'unchanged')
        self.assertEqual(self.active, PERFORMANCE)

    def test_missing_saver_is_reported_without_mutation(self):
        self.installed.remove(windows_power.SAVER)
        self.assertEqual(self.apply('status')['power'], 'unavailable')
        self.assertEqual(self.apply('enter')['reason'], 'power-plan-unavailable')
        self.assertEqual(self.active, BALANCED)
        self.assertFalse(self.receipt.exists())

    def apply(self, action):
        return windows_power._transition('power-saving-' + action, self.receipt)

    def test_device_route_requires_a_grant_and_honors_emergency_stop(self):
        with TestClient(main.app) as client, \
                patch.object(command_deck, 'validate_device_token', return_value=True), \
                patch.object(command_deck.identity, 'stopped', return_value=True), \
                patch.object(command_deck.device_manager, 'request', new_callable=AsyncMock) as dispatch, \
                patch.dict('os.environ', {'JARVIS_COMMAND_DECK_DEVICES': 'test-phone', 'JARVIS_ADMIN_DB': 'fixture'}):
            body = {'action': 'power-saving-enter'}
            self.assertEqual(client.post('/api/v1/command-deck/other-phone', json=body).status_code, 403)
            self.assertEqual(client.post('/api/v1/command-deck/test-phone', json=body).status_code, 423)
            self.assertEqual(client.post('/api/v1/command-deck/test-phone',
                                         json={**body, 'scheme': PERFORMANCE}).status_code, 422)
            dispatch.assert_not_awaited()

    def test_device_route_returns_worker_readback_and_audit(self):
        with TestClient(main.app) as client, \
                patch.object(command_deck, 'validate_device_token', return_value=True), \
                patch.object(command_deck.identity, 'stopped', return_value=False), \
                patch.object(command_deck.identity, 'transaction'), \
                patch.object(command_deck.identity, 'throttle', return_value=True), \
                patch.object(command_deck.identity, 'audit') as audit, \
                patch.object(command_deck.device_manager, 'request', new_callable=AsyncMock) as dispatch, \
                patch.dict('os.environ', {'JARVIS_COMMAND_DECK_DEVICES': 'test-phone', 'JARVIS_ADMIN_DB': 'fixture'}):
            body = {'action': 'power-saving-enter'}
            dispatch.return_value = {'ok': True, 'power': 'managed', 'internal': 'fixture'}
            response = client.post('/api/v1/command-deck/test-phone', json=body)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {**body, 'ok': True, 'state': 'acknowledged', 'power': 'managed'})
            dispatch.assert_awaited_once_with('uri-windows', 'command_deck', body, timeout=5)
            self.assertEqual([call.args[2] for call in audit.call_args_list],
                             ['command-deck-requested', 'command-deck-delivered'])
