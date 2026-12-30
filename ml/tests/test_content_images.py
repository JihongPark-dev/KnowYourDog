import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image

from kyd_ml import content_images as ci


class ContentImagesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.raw = self.tmp / "raw"
        self.raw.mkdir()
        img = Image.new("RGB", (1024, 768), (200, 120, 40))
        img.save(self.raw / "pumpkin_bites.jpg", exif=b"Exif\x00\x00fake")
        os.utime(self.raw / "pumpkin_bites.jpg", (1798156800, 1798156800))  # 2026-12-25 local-ish
        (self.raw / "Bad Name.jpg").write_bytes((self.raw / "pumpkin_bites.jpg").read_bytes())

    def test_square_webp_without_metadata_named_by_hash_and_old_versions_removed(self):
        out = self.tmp / "out"
        out.mkdir()
        (out / "pumpkin_bites.000000000000.webp").write_bytes(b"old")
        done = ci.build_set("recipes", self.raw, out)
        self.assertEqual(list(done), ["pumpkin_bites"])  # the badly named file is skipped
        files = list(out.glob("*.webp"))
        self.assertEqual(len(files), 1)
        self.assertEqual(done["pumpkin_bites"]["url"], f"content/images/recipes/{files[0].name}")
        with Image.open(files[0]) as im:
            self.assertEqual(im.size, (ci.SIZE, ci.SIZE))
            self.assertEqual(im.format, "WEBP")
            self.assertNotIn("exif", im.info)
        self.assertRegex(done["pumpkin_bites"]["generated_on"], r"^\d{4}-\d{2}-\d{2}$")
        # same input → same file name (immutable, cacheable)
        self.assertEqual(ci.build_set("recipes", self.raw, out), done)

    def test_recipe_records_pass_the_recipe_image_rules(self):
        from kyd_ml import recipes
        rdir = self.tmp / "recipes"
        rdir.mkdir()
        (rdir / "pumpkin_bites.json").write_text(json.dumps({"id": "pumpkin_bites", "title": "x"}, indent=2) + "\n")
        (rdir / "no_image.json").write_text(json.dumps({"id": "no_image"}, indent=2) + "\n")
        done = {"pumpkin_bites": {"url": "content/images/recipes/pumpkin_bites.abc.webp", "bytes": 1,
                                  "generated_on": "2026-12-25"}}
        changed, missing = ci.write_recipe_records(done, ci.SETS["recipes"], rdir)
        self.assertEqual((changed, missing), (1, ["no_image"]))
        img = json.loads((rdir / "pumpkin_bites.json").read_text())["image"]
        self.assertEqual(img["license"], "ai_illustration")
        self.assertTrue(img["terms_url"].startswith("https://"))
        self.assertIn(img["license"], recipes.LICENSES)
        self.assertEqual(ci.write_recipe_records(done, ci.SETS["recipes"], rdir)[0], 0)  # unchanged on rerun


if __name__ == "__main__":
    unittest.main()
