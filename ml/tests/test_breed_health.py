import html
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import breed_health as H  # noqa: E402

HEALTH = ("<p>Generally a healthy breed, the Dachshund can live 12 to 16 years. To prevent disc damage to the "
          "Dachshund's long back, be vigilant about keeping him from becoming overweight.</p>")


def page(health: dict | None) -> str:
    props = {"settings": {"breed_data": {
        "health": {"dachshund": health} if health else {},
        "clubs": {"dachshund": {"national_breed_club": "Dachshund Club of America, Inc.",
                                "national_breed_club_url": "http://www.dachshundclubofamerica.org"}},
    }}}
    return f'<div data-js-component="breedPage" data-js-props="{html.escape(json.dumps(props), quote=True)}"></div>'


class ParseTest(unittest.TestCase):
    def test_fields(self):
        rec = H.parse_breed_page(page({
            "breed_name": "Dachshund", "akc_org_health": HEALTH, "mp_health": "<p>Most are healthy.</p>",
            "tests_pipe_delimited_list": "Patella Evaluation | Cardiac Exam | Ophthalmologist Evaluation",
            "parent_club_health_statement_link": "https://example.org/x.pdf",
        }), "dachshund")
        self.assertTrue(rec["has_health"])
        self.assertEqual(rec["tests"], ["Patella Evaluation", "Cardiac Exam", "Ophthalmologist Evaluation"])
        self.assertEqual(rec["club"], "Dachshund Club of America, Inc.")
        self.assertTrue(rec["text"]["akc_org_health"].startswith("Generally a healthy breed"))
        self.assertNotIn("<p>", rec["text"]["akc_org_health"])

    def test_tests_fallback_and_missing(self):
        rec = H.parse_breed_page(page({"test_1": "Hip Evaluation", "test_2": "", "test_3": "BAER Testing"}),
                                 "dachshund")
        self.assertEqual(rec["tests"], ["Hip Evaluation", "BAER Testing"])
        self.assertFalse(H.parse_breed_page(page(None), "dachshund")["has_health"])
        self.assertIsNone(H.parse_breed_page("<html></html>", "dachshund"))


class GlossaryTest(unittest.TestCase):
    def test_exact_patterns_drop(self):
        g = H.TestsGlossary({"tests": {"Hip Evaluation": "hips"}, "drop": ["No recommended health tests"],
                             "patterns": [["^Lafora.*DNA Test$", "epilepsy"], ["^(.+?) -\\s*DNA Test$", "DNA test for {1}"]]})
        self.assertEqual(g.explain("hip evaluation"), "hips")
        self.assertEqual(g.explain("Lafora Disease - DNA Test"), "epilepsy")
        self.assertEqual(g.explain("Foo Syndrome (FS) - DNA Test"), "DNA test for Foo Syndrome (FS)")
        self.assertEqual(g.explain("Something else"), "")
        self.assertTrue(g.dropped("No recommended health tests"))


class ValidateTest(unittest.TestCase):
    TEXT = H.strip_html(HEALTH)

    def cond(self, **over):
        c = {"key": "intervertebral_disc_disease", "condition": "Back and disc problems (IVDD)", "area": "spine_back",
             "note": "The long back is prone to disc injury; keeping a lean weight lowers the strain on the spine.",
             "evidence": ["To prevent disc damage to the Dachshund's long back"]}
        c.update(over)
        return c

    def test_ok(self):
        self.assertEqual(H.validate_condition(self.cond(), self.TEXT), [])

    def test_evidence_must_be_on_the_page(self):
        errs = H.validate_condition(self.cond(evidence=["Dachshunds often go blind early in life"]), self.TEXT)
        self.assertTrue(any("not found" in e for e in errs))

    def test_note_may_not_copy(self):
        note = "To prevent disc damage to the Dachshund's long back, be vigilant about weight."
        self.assertTrue(any("copies" in e for e in H.validate_condition(self.cond(note=note), self.TEXT)))

    def test_area_and_key(self):
        errs = H.validate_condition(self.cond(area="spine", key="IVDD"), self.TEXT)
        self.assertEqual(len(errs), 2)


if __name__ == "__main__":
    unittest.main()
