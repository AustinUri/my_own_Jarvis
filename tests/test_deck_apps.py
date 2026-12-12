import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from cloud_client import windows_apps
from cloud_core.app import command_deck, main


class AppLibraryTests(unittest.TestCase):
    def test_catalog_cache_rejects_expired_or_damaged_inventory(self):
        with TemporaryDirectory() as location:
            cache = Path(location) / 'catalog.json'
            rows = [{'id': 'a'*24, 'name': 'Synthetic app'}]
            windows_apps.write_catalog(cache, rows)
            now = cache.stat().st_mtime
            self.assertEqual(windows_apps.read_catalog(cache, now + 1), rows)
            self.assertIsNone(windows_apps.read_catalog(cache, now + windows_apps.CATALOG_TTL))
            cache.write_text('not JSON')
            self.assertIsNone(windows_apps.read_catalog(cache, cache.stat().st_mtime))

    def test_steam_manifest_requires_an_installed_local_game(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            (root / "steamapps/common/Synthetic Game").mkdir(parents=True)
            for ident, folder, flags in ((123, "Synthetic Game", 4), (456, "../other", 4),
                                         (789, "Synthetic Game", 2)):
                (root / f"steamapps/appmanifest_{ident}.acf").write_text(
                    f'"appid" "{ident}"\n"name" "Synthetic Game"\n"StateFlags" "{flags}"\n"installdir" "{folder}"')
            self.assertEqual([game[0] for game in windows_apps.steam_games(root / "steam.exe")], ['123'])

    def test_app_route_requires_current_device_and_opaque_id(self):
        endpoint = '/api/v1/command-deck/reader/apps'
        with (patch.dict(os.environ, {'JARVIS_COMMAND_DECK_DEVICES': 'reader', 'JARVIS_ADMIN_DB': 'fixture'}),
              patch.object(command_deck, 'validate_device_token', return_value=False) as pairing,
              patch.object(command_deck.identity, 'stopped', return_value=True) as stopped,
              patch.object(command_deck.identity, 'transaction'),
              patch.object(command_deck.identity, 'audit'),
              patch.object(command_deck.identity, 'throttle', return_value=True),
              patch.object(command_deck.device_manager, 'request', new_callable=AsyncMock) as dispatch,
              TestClient(main.app) as cloud):
            self.assertEqual(cloud.get(endpoint).status_code, 401)
            pairing.return_value = True
            self.assertEqual(cloud.get('/api/v1/command-deck/guest/apps').status_code, 403)
            self.assertEqual(cloud.get(endpoint).status_code, 423)
            stopped.return_value = False
            self.assertEqual(cloud.post(endpoint, json={'action': 'app-launch', 'target': 'cmd.exe'}).status_code, 422)
            self.assertEqual(cloud.post(endpoint, json={'action': 'app-launch', 'target': 'b'*24,
                                                        'args': ['synthetic']}).status_code, 422)
            dispatch.assert_not_awaited()
            dispatch.return_value = {'ok': True, 'apps': [{'id': 'a'*24, 'name': 'Test', 'kind': 'desktop',
                                                           'path': 'private fixture', 'icon': 'aW1hZ2U='}]}
            self.assertEqual(cloud.get(endpoint).json()['apps'],
                             [{'id': 'a'*24, 'name': 'Test', 'kind': 'desktop', 'icon': 'aW1hZ2U='}])
            dispatch.return_value = {'ok': True}
            self.assertTrue(cloud.post(endpoint, json={'action': 'app-focus', 'target': 'a'*24}).json()['ok'])
