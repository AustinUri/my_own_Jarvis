import unittest

from core.config import AppConfig
from workspace.public_config import EDITABLE, public_config


class PublicConfigTests(unittest.TestCase):
    def test_only_dashboard_fields_are_projected(self):
        config = AppConfig()
        config.ai_api_key = 'private-fixture'
        config.tavily_api_key = 'private-fixture'
        config.google_calendar_client_secret_path = 'private-fixture'
        view = public_config(config)
        self.assertNotIn('private-fixture', view.values())
        self.assertNotIn('ai_base_url', view)
        self.assertNotIn('cloud_base_url', view)
        self.assertTrue(EDITABLE <= view.keys())
        self.assertEqual(view['ai_model_name'], config.ai_model_name)
