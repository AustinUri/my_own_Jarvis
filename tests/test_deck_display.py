import unittest
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient

from cloud_client import windows_deck
from cloud_core.app import command_deck, main


class DeckDisplayTest(unittest.TestCase):
    def test_display_dispatch_checks_the_desktop_and_windows_result(self):
        windows = Mock()
        with patch.object(windows_deck.ctypes, 'windll', windows, create=True), \
                patch.object(windows_deck, 'desktop_issue', return_value='desktop-locked') as desktop:
            post = windows.user32.PostMessageW
            self.assertEqual(windows_deck.run({'action': 'display-off'})['reason'], 'desktop-locked')
            post.assert_not_called()
            desktop.return_value = None
            self.assertEqual(windows_deck.run({'action': 'display-off', 'extra': True})['reason'], 'invalid-action')
            post.assert_not_called()
            post.return_value = 1
            self.assertTrue(windows_deck.run({'action': 'display-off'})['ok'])
            post.assert_called_once_with(0xFFFF, 0x0112, 0xF170, 2)
            post.return_value = 0
            self.assertEqual(windows_deck.run({'action': 'display-on'})['reason'], 'display-request-failed')
            post.assert_called_with(0xFFFF, 0x0112, 0xF170, -1)

    def test_display_route_checks_pairing_grant_and_emergency_stop(self):
        with TestClient(main.app) as client, \
                patch.object(command_deck, 'validate_device_token', return_value=False) as paired, \
                patch.object(command_deck.identity, 'stopped', return_value=True) as stopped, \
                patch.object(command_deck.identity, 'transaction'), \
                patch.object(command_deck.identity, 'audit') as audit, \
                patch.object(command_deck.identity, 'throttle', return_value=True), \
                patch.object(command_deck.device_manager, 'request', new_callable=AsyncMock) as dispatch, \
                patch.dict('os.environ', {'JARVIS_COMMAND_DECK_DEVICES': 'owner-phone', 'JARVIS_ADMIN_DB': 'fixture'}):
            body = {'action': 'display-off'}
            url = '/api/v1/command-deck/owner-phone'
            self.assertEqual(client.post(url, json=body).status_code, 401)
            paired.return_value = True
            self.assertEqual(client.post('/api/v1/command-deck/guest-phone', json=body).status_code, 403)
            self.assertEqual(client.post(url, json=body).status_code, 423)
            dispatch.assert_not_awaited()
            stopped.return_value = False
            dispatch.return_value = {'ok': True}
            self.assertEqual(client.post(url, json=body).json(), {**body, 'ok': True, 'state': 'acknowledged'})
            dispatch.assert_awaited_once_with('uri-windows', 'command_deck', body, timeout=5)
            self.assertEqual([call.args[2] for call in audit.call_args_list],
                             ['command-deck-requested', 'command-deck-delivered'])
