import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.restore_skill_harvest import ROOT, restore, safe_path


class SkillHarvestRestoreTests(unittest.TestCase):
    def test_checked_in_lock_covers_the_historical_index(self):
        lock = json.loads((ROOT / "skills/harvest-lock.json").read_text(encoding="utf-8"))
        sources = {source["id"]: source for source in lock["historical"]["sources"]}
        self.assertEqual(len(sources), 20)
        self.assertEqual(len({row["path"] for row in lock["index"]}), 157)
        for row in lock["index"]:
            source, path = row["path"].split("/", 1)
            self.assertRegex(sources[source]["sha256"][path], r"^[a-f0-9]{64}$")

    def test_offline_restore_rejects_mismatches_and_keeps_existing_files(self):
        content = b"---\nname: example\n---\n"
        row = {"path": "example/SKILL.md", "bytes": len(content)}
        source = {
            "id": "example", "repo": "example/repo", "commit": "a" * 40,
            "class": "ready-skill", "files": 1, "bytes": len(content),
            "sha256": {"SKILL.md": hashlib.sha256(content).hexdigest()},
        }
        manifest = {"format": 1, "historical": {"sources": [source]}, "index": [row], "supplements": []}
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            cache = base / "cache"
            incoming = cache / "example/SKILL.md"
            incoming.parent.mkdir(parents=True)
            incoming.write_bytes(content)
            dest = base / "packs"
            self.assertEqual(restore(manifest, dest, cache), (1, 1, 1))
            self.assertEqual(restore(manifest, dest, cache), (1, 1, 1))
            incoming.write_bytes(b"changed on disk")
            with self.assertRaisesRegex(ValueError, "checksum differs"):
                restore(manifest, base / "unused", cache)
            self.assertFalse((base / "unused").exists())
            incoming.write_bytes(content)
            installed = dest / "example/SKILL.md"
            installed.write_bytes(b"preserve local revision")
            with self.assertRaisesRegex(ValueError, "Existing harvest file differs"):
                restore(manifest, dest, cache)
            self.assertEqual(installed.read_bytes(), b"preserve local revision")

    def test_platform_unsafe_paths_are_rejected(self):
        for path in ("../SKILL.md", "/SKILL.md", "tools\\run.ps1", "AUX.txt", "safe//file", "C:/file"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                safe_path(path)


if __name__ == "__main__":
    unittest.main()
