import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import breed_care as C  # noqa: E402

GROOM = ("Although mostly a 'wash and wear' breed, some routine grooming will help. A quick going-over daily with a "
         "short-bristled brush or a grooming mitt will keep his coat shiny and healthy. He does not need to be bathed often.")
TRAIN = "The breed is sensitive and responds best to praise and treats; harsh corrections are counterproductive."


class ValidateTipTest(unittest.TestCase):
    def tip(self, tip, *evidence):
        return {"tip": tip, "evidence": list(evidence)}

    def test_ok(self):
        t = self.tip("A short daily rub with a soft brush or grooming mitt keeps the coat glossy; baths are rarely needed.",
                     "A quick going-over daily with a short-bristled brush or a grooming mitt")
        self.assertEqual(C.validate_tip(t, "grooming", GROOM), [])

    def test_evidence_and_copy(self):
        t = self.tip("A quick going-over daily with a short-bristled brush or a grooming mitt is good.",
                     "brush the coat every hour of the day")
        errs = C.validate_tip(t, "grooming", GROOM)
        self.assertTrue(any("not found" in e for e in errs))
        self.assertTrue(any("copies" in e for e in errs))

    def test_aversive_training(self):
        bad = self.tip("Punish mistakes quickly so the dog learns who is in charge of the house.",
                       "responds best to praise and treats")
        self.assertTrue(any("aversive" in e for e in C.validate_tip(bad, "training", TRAIN)))
        ok = self.tip("Use praise and treats, never punish: this sensitive breed shuts down with harshness.",
                      "responds best to praise and treats")
        self.assertEqual([e for e in C.validate_tip(ok, "training", TRAIN) if "aversive" in e], [])

    def test_diet_claims(self):
        self.assertEqual(C.diet_claims("A raw diet with grain-free kibble at 26% protein."), ["raw", "grain-free", "26%", "protein"])
        self.assertEqual(C.diet_claims("Don't add calcium supplements to a growing puppy's food."), [])
        self.assertEqual(C.diet_claims("Keep him lean; extra weight strains the joints."), [])

    def test_jaccard(self):
        self.assertGreater(C._jaccard("Brush the coat daily with a mitt", "Brush the coat daily using a mitt"), 0.6)
        self.assertLess(C._jaccard("Brush the coat daily", "Long walks and a fenced yard"), 0.2)


if __name__ == "__main__":
    unittest.main()
