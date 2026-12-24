"""Run: ml/.venv/bin/python -m unittest discover -s ml/tests (offline)."""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import recipes as r  # noqa: E402

FOODS = {"Pumpkin (plain, cooked)": "safe", "Bananas": "safe", "Plain yogurt": "caution", "Grapes & raisins": "toxic"}
TRUSTED = ["akc.org", "fdc.nal.usda.gov"]
ING = {
    "water": {"name": "Water", "free": True, "kcal_per_100g": 0, "fdc_id": None},
    "pumpkin": {"name": "Pumpkin", "food": "Pumpkin (plain, cooked)", "kcal_per_100g": 34, "fdc_id": 1},
    "banana": {"name": "Banana", "food": "Bananas", "kcal_per_100g": 89, "fdc_id": 2},
    "yogurt": {"name": "Yogurt", "food": "Plain yogurt", "kcal_per_100g": 61, "fdc_id": 3},
    "grapes": {"name": "Grapes", "food": "Grapes & raisins", "kcal_per_100g": 69, "fdc_id": 4},
    "nocal": {"name": "Pumpkin, no data", "food": "Pumpkin (plain, cooked)", "kcal_per_100g": None, "fdc_id": None},
}
GOOD = {
    "id": "pumpkin_bites", "status": "verified", "reviewed_by": "Vet", "reviewed_on": "2026-12-21",
    "title": "Pumpkin bites", "summary": "Frozen bites.", "kind": "treat",
    "ingredients": [{"ingredient": "pumpkin", "grams": 200}, {"ingredient": "banana", "grams": 100},
                    {"ingredient": "water", "grams": 50}],
    "steps": ["Mix.", "Freeze."], "active_minutes": 10, "passive_minutes": 180,
    "yield": {"count": 20, "unit": "bite"}, "life_stages": ["adult"], "tags": ["frozen"],
    "storage": "Freezer, one month.",
    "sources": {"akc": {"title": "AKC pumpkin", "url": "https://www.akc.org/x/"}},
    "safety_notes": [{"text": "Plain pumpkin only.", "src": ["akc"]}],
    "image": {"file": "pumpkin_bites.jpg", "license": "own", "author": "Owner"},
}


def errors(doc):
    return r.validate(doc, ING, FOODS, TRUSTED, doc.get("id"))[0]


class RecipeTest(unittest.TestCase):
    def test_good_recipe_passes_and_kcal_is_computed(self):
        self.assertEqual(errors(GOOD), [])
        self.assertEqual(r.kcal_total(GOOD, ING), 157.0)  # 200 g × 34 + 100 g × 89, water free
        e = r.app_entry(GOOD, ING)
        self.assertAlmostEqual(e["kcal_per_unit"], 7.85, delta=0.051)  # 157 / 20, rounded to 0.1
        self.assertIn("https://fdc.nal.usda.gov/food-details/1/nutrients", [s["url"] for s in e["sources"]])
        self.assertEqual([i.get("food") for i in e["ingredients"]], ["Pumpkin (plain, cooked)", "Bananas", None])

    def bad(self, change, needle):
        doc = copy.deepcopy(GOOD)
        change(doc)
        errs = errors(doc)
        self.assertTrue(any(needle in e for e in errs), f"expected {needle!r} in {errs}")

    def test_caution_and_toxic_ingredients_fail(self):
        self.bad(lambda d: d["ingredients"].append({"ingredient": "yogurt", "grams": 50}), "not 'safe'")
        self.bad(lambda d: d["ingredients"].append({"ingredient": "grapes", "grams": 50}), "not 'safe'")
        errs = r.ingredient_errors({"y": ING["yogurt"], "x": {"name": "X", "food": "Mystery"}}, FOODS)
        self.assertTrue(any("caution" in e for e in errs) and any("not in lib/data/foods.ts" in e for e in errs))

    def test_rules(self):
        self.bad(lambda d: d.update(active_minutes=25), "active_minutes")
        self.bad(lambda d: d["sources"].update(blog={"title": "b", "url": "https://dogblog.example/x"}), "trusted")
        self.bad(lambda d: d["ingredients"].extend({"ingredient": i, "grams": 1} for i in ("nocal", "yogurt")) or
                 d["ingredients"].extend([{"ingredient": "grapes", "grams": 1}, {"ingredient": "banana", "grams": 1}]),
                 "listed twice")
        self.bad(lambda d: d["safety_notes"][0].update(src=["nope"]), "not in sources")
        self.bad(lambda d: d.update(tags=["spicy"]), "tags")
        self.bad(lambda d: d.update(image={"file": "a.jpg", "license": "CC-BY-4.0"}), "license_url")
        self.bad(lambda d: d.pop("image"), "verified but image")
        self.bad(lambda d: d.update(image={"file": "a.webp", "license": "ai_illustration"}), "image.generator")
        self.bad(lambda d: d.update(image={"file": "a.webp", "license": "ai_illustration", "generator": "Google Flow",
                                           "generated_on": "2026-12-23"}), "image.terms_url")
        self.bad(lambda d: d.update(ingredients=[{"ingredient": "nocal", "grams": 100}]), "verified but ingredient")
        self.bad(lambda d: d.update(id="Pumpkin-Bites"), "snake_case")

    def test_draft_may_be_incomplete(self):
        doc = copy.deepcopy(GOOD)
        doc.update(status="draft", ingredients=[{"ingredient": "nocal", "grams": 100}])
        doc.pop("image")
        errs, block = r.validate(doc, ING, FOODS, TRUSTED, doc["id"])
        self.assertEqual(errs, [])
        self.assertEqual(len(block), 2)  # no calories + no image
        self.assertIsNone(r.kcal_total(doc, ING))

    def test_reads_app_food_list_and_trusted_domains(self):
        foods = r.load_foods()
        self.assertEqual(foods.get("Chocolate"), "toxic")
        self.assertEqual(foods.get("Plain yogurt"), "caution")
        self.assertEqual(foods.get("Carrots"), "safe")
        self.assertIn("fdc.nal.usda.gov", r.load_trusted())


class ImagePromptTest(unittest.TestCase):
    def test_style_file_and_prompts(self):
        style = json.loads(r.IMAGE_STYLE.read_text(encoding="utf-8"))
        ids = {d["id"] for _, d in r.load_all()}
        self.assertTrue(set(style["pilot"]) <= ids)
        banned = ("ghibli", "disney", "pixar", "sanrio", "in the style of")  # our own style only (D-031)
        for s in style["styles"].values():
            self.assertFalse(any(b in s["text"].lower() for b in banned), s["name"])
        doc = {"image_prompt": "Small orange biscuits on a rack."}
        p = r.build_prompt(doc, style, "A")
        self.assertIn("Small orange biscuits", p)
        self.assertIn("no text", p)

    def test_ai_illustration_with_record_passes(self):
        doc = json.loads(json.dumps(GOOD))
        doc["image"] = {"file": "a.webp", "license": "ai_illustration", "generator": "Google Flow",
                        "terms_url": "https://policies.google.com/terms", "generated_on": "2026-12-23"}
        self.assertEqual(errors(doc), [])


if __name__ == "__main__":
    unittest.main()
