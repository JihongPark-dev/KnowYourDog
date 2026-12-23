import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import dog_facts as df  # noqa: E402
from kyd_ml import seasonal as S  # noqa: E402

URL = "https://www.akc.org/expert-advice/health/heatstroke-in-dogs/"
PAGE = ("Heatstroke can happen quickly. Never leave your dog in a parked car, even with the windows cracked, because "
        "the temperature inside rises fast. Excessive panting and bright red gums are early signs of overheating. "
        "Take your dog to the veterinarian immediately if you suspect heatstroke.")


class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name)
        (self.cache / (df.slug(URL) + ".json")).write_text(
            '{"url": "%s", "title": "Heatstroke", "text": "%s"}' % (URL, PAGE), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def item(self, **over):
        f = {"id": "heat_car", "kind": "dont", "category": "heat", "months": [5, 6, 7, 8, 9],
             "title": "Keep your dog out of parked cars",
             "why": "A closed car heats up quickly even with a window open, so a dog inside can overheat.",
             "source": {"title": "Heatstroke", "url": URL},
             "evidence": ["Never leave your dog in a parked car, even with the windows cracked"], "status": "verified"}
        f.update(over)
        return f

    def errs(self, f):
        return S.validate_item(f, ["akc.org"], self.cache)[0]

    def test_ok(self):
        self.assertEqual(self.errs(self.item()), [])

    def test_holiday_needs_occasion(self):
        self.assertTrue(any("occasion" in e for e in self.errs(self.item(category="holiday"))))
        self.assertEqual(self.errs(self.item(category="holiday", occasion="july_4", months=[7])), [])

    def test_months(self):
        self.assertTrue(self.errs(self.item(months=[0, 13])))
        self.assertTrue(self.errs(self.item(months=[])))

    def test_urgent_only_for_signs(self):
        self.assertTrue(any("urgent" in e for e in self.errs(self.item(urgent=True))))
        sign = self.item(id="heat_gums", kind="sign", urgent=True, title="Bright red gums can mean overheating",
                         why="Heavy panting with bright red gums is an early sign; get to a vet right away if you suspect it.",
                         evidence=["Take your dog to the veterinarian immediately if you suspect heatstroke"])
        self.assertEqual(self.errs(sign), [])

    def test_evidence_and_copy(self):
        errs = self.errs(self.item(why="Never leave your dog in a parked car, even with the windows cracked, ok.",
                                   evidence=["this sentence is not on the page at all, really"]))
        self.assertTrue(any("not found" in e for e in errs))
        self.assertTrue(any("copies" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
