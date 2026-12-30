import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import breed_health as H  # noqa: E402

FACTS = {"_extracted": {"ckc_text": {"Health": "Testing puppy eyes for Collie Eye Anomaly is important."},
                        "rkc_text": ["Line one.", "Line two."]}}


class OtherHealthTextTest(unittest.TestCase):
    def test_text_per_club(self):
        self.assertIn("Collie Eye Anomaly", H.other_health_text(FACTS, "ckc"))
        self.assertEqual(H.other_health_text(FACTS, "rkc"), "Line one.\nLine two.")
        self.assertEqual(H.other_health_text(FACTS, "ukc"), "")

    def test_evidence_checked_against_club_text(self):
        c = {"key": "collie_eye_anomaly", "condition": "Collie eye anomaly", "area": "eyes",
             "note": "An inherited eye problem; ask whether the puppy had an eye check.",
             "evidence": ["testing for hip dysplasia is important"]}
        errs = H.validate_condition(c, H.other_health_text(FACTS, "ckc"))
        self.assertTrue(any("not found" in e for e in errs))
