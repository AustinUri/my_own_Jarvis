import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.capabilities.image_factory import produce


class ImageFactoryTests(unittest.TestCase):
    def test_runtime_artwork_has_two_hashed_derivatives_and_a_prompt(self):
        facts = {'name': 'Test ceramics', 'category': 'Pottery', 'services': ['Stoneware']}
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / 'images'
            receipt = json.loads(produce(folder, facts).read_text(encoding='utf-8'))
            self.assertEqual(receipt['mode'], 'illustration')
            self.assertIn('Stoneware', receipt['prompt'])
            self.assertEqual([row['width'] for row in receipt['derivatives']], [480, 960])
            self.assertTrue(all((folder / row['file']).stat().st_size == row['bytes']
                                for row in receipt['derivatives']))

    def test_requested_diffusion_fails_without_local_server(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {'JARVIS_COMFYUI_URL': ''}):
            folder = Path(directory) / 'images'
            with self.assertRaisesRegex(ValueError, 'loopback ComfyUI'):
                produce(folder, {'name': 'Test'}, mode='diffusion')
            self.assertFalse(folder.exists())
