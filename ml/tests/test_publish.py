import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import publish as P  # noqa: E402

T0 = datetime(2026, 12, 22, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 23, tzinfo=timezone.utc)


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.assets, self.out = root / "assets", root / "out"
        self.assets.mkdir()
        (self.assets / "a.json").write_text('{"version": 1, "items": [1]}', encoding="utf-8")
        (self.assets / "b.json").write_text('{"version": 1, "items": []}', encoding="utf-8")
        self.names = {"alpha": {"file": "a.json", "format": 1, "min_app": "1.0.0"},
                      "beta": {"file": "b.json", "format": 2, "min_app": "1.2.0"}}

    def tearDown(self):
        self.tmp.cleanup()

    def test_versioned_files_and_manifest(self):
        m, changed = P.publish(self.names, self.out, self.assets, now=T0)
        self.assertEqual(sorted(changed), ["alpha", "beta"])
        e = m["datasets"]["alpha"]
        data = (self.assets / "a.json").read_bytes()
        self.assertEqual(e["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(e["version"], e["sha256"][:12])
        self.assertEqual((self.out / e["url"]).read_bytes(), data)
        self.assertEqual(m["datasets"]["beta"]["format"], 2)
        self.assertEqual(m["datasets"]["beta"]["min_app"], "1.2.0")
        on_disk = json.loads((self.out / "manifest.json").read_text())
        self.assertEqual(on_disk, m)
        self.assertEqual(m["published_at"], "2026-12-22T00:00:00Z")

    def test_unchanged_keeps_manifest(self):
        P.publish(self.names, self.out, self.assets, now=T0)
        m, changed = P.publish(self.names, self.out, self.assets, now=T1)
        self.assertEqual(changed, [])
        self.assertEqual(m["published_at"], "2026-12-22T00:00:00Z")

    def test_change_adds_new_file_keeps_old(self):
        m0, _ = P.publish(self.names, self.out, self.assets, now=T0)
        (self.assets / "a.json").write_text('{"version": 1, "items": [1, 2]}', encoding="utf-8")
        m1, changed = P.publish(self.names, self.out, self.assets, now=T1)
        self.assertEqual(changed, ["alpha"])
        self.assertNotEqual(m0["datasets"]["alpha"]["version"], m1["datasets"]["alpha"]["version"])
        self.assertTrue((self.out / m0["datasets"]["alpha"]["url"]).exists())  # old apps mid-download still work
        self.assertEqual(m1["datasets"]["beta"], m0["datasets"]["beta"])

    def test_invalid_json_refused(self):
        (self.assets / "a.json").write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            P.publish(self.names, self.out, self.assets, now=T0)

    def test_repo_formats_match_assets(self):
        formats = P.load_formats()
        for name, f in formats.items():
            self.assertTrue((P.ASSETS / f["file"]).exists(), name)
            self.assertTrue(hasattr(__import__(f"kyd_ml.{name}", fromlist=["main"]), "main"), name)


if __name__ == "__main__":
    unittest.main()
