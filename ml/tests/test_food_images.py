"""Run: ml/.venv/bin/python -m unittest discover -s ml/tests"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kyd_ml import food_images as f  # noqa: E402


class FoodImagesTest(unittest.TestCase):
    def test_every_food_has_one_prompt_and_a_unique_id(self):
        names = f.food_names(f.FOODS_TS.read_text(encoding="utf-8"))
        prompts = json.loads(f.PROMPTS.read_text(encoding="utf-8"))["prompts"]
        self.assertGreaterEqual(len(names), 100)
        self.assertEqual(sorted(names), sorted(prompts))
        self.assertEqual(len({f.food_id(n) for n in names}), len(names))

    def test_ids_and_rules(self):
        self.assertEqual(f.food_id("Grapes & raisins"), "grapes_and_raisins")
        self.assertEqual(f.food_id("Apples (no core or seeds)"), "apples")
        style = json.loads(f.STYLE.read_text(encoding="utf-8"))
        p = f.build_prompt("A few red strawberries.", style, style["chosen"]).lower()
        for must in ("no text", "no people", "dogs"):
            self.assertIn(must, p)
        for banned in ("ghibli", "disney", "pixar", "in the style of"):
            self.assertNotIn(banned, p)


if __name__ == "__main__":
    unittest.main()
