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


class FoodRecordsTest(unittest.TestCase):
    def test_keyed_by_food_name(self):
        import json
        import tempfile
        from pathlib import Path

        from kyd_ml import content_images as CI

        with tempfile.TemporaryDirectory() as d:
            ts = Path(d) / "foods.ts"
            ts.write_text("{ name: 'Chocolate', status: 'toxic', }\n{ name: 'Apples (no seeds)', status: 'safe', }\n")
            out = Path(d) / "food_images.json"
            done = {"chocolate": {"url": "content/images/food/chocolate.abc.webp", "generated_on": "2026-12-28"}}
            missing = CI.write_food_records(done, CI.SETS["food"], ts, out)
            self.assertEqual(missing, ["Apples (no seeds)"])
            data = json.loads(out.read_text())
            self.assertEqual(data["images"]["Chocolate"]["url"], "content/images/food/chocolate.abc.webp")


class QuizRecordsTest(unittest.TestCase):
    def test_keyed_by_breed_id(self):
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "quiz.json"
            q.write_text(json.dumps({"pool": [{"id": "pug", "name": "Pug"}, {"id": "akita", "name": "Akita"}]}))
            out = Path(d) / "quiz_images.json"
            done = {"pug": {"url": "content/images/quiz/pug.abc.webp", "generated_on": "2026-12-30"}}
            missing = ci.write_quiz_records(done, ci.SETS["quiz"], q, out)
            self.assertEqual(missing, ["akita"])
            data = json.loads(out.read_text())
            self.assertEqual(list(data["images"]), ["pug"])
            self.assertEqual(data["images"]["pug"]["license"], "ai_illustration")
