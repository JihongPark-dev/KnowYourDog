import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import dog_facts as df
from kyd_ml import dog_signals as ds

URL = "https://www.akc.org/expert-advice/x/"
ITEM = {"id": "leans_on_you", "group": "with_you", "moods": ["happy"], "behavior": "Leans against you",
        "meaning": "Your dog usually feels safe beside you and would like to stay close for a while.",
        "what_to_do": "Enjoy it, and give a slow scratch.", "source": {"title": "X", "url": URL},
        "evidence": ["Leaning is a sign of trust and affection in many dogs."], "status": "verified"}


class DogSignalsTest(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp())
        (self.cache / (df.slug(URL) + ".json")).write_text(json.dumps(
            {"url": URL, "title": "X", "text": "Leaning is a sign of trust and affection in many dogs."}))

    def errs(self, **change):
        return ds.validate({**ITEM, **change}, ["akc.org"], self.cache)[0]

    def test_good_item(self):
        self.assertEqual(self.errs(), [])

    def test_certain_meaning_rejected(self):
        self.assertTrue(any("certain" in e for e in self.errs(meaning="Your dog feels safe beside you and loves you very much.")))

    def test_see_vet_needs_note(self):
        self.assertTrue(any("vet_note" in e for e in self.errs(moods=["see_vet"])))

    def test_evidence_must_be_on_page(self):
        self.assertTrue(any("not found" in e for e in self.errs(evidence=["Leaning means the dog is being dominant."])))

    def test_bad_group_and_mood(self):
        self.assertEqual(len(self.errs(group="x", moods=["angry"])), 2)


if __name__ == "__main__":
    unittest.main()
