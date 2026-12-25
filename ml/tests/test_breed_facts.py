"""Run: ml/.venv/bin/python -m unittest discover -s ml/tests"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import breed_facts as bf  # noqa: E402

KNOWN = {
    "maltese": {"name": "Maltese", "kind": "breed", "parents": []},
    "toy_poodle": {"name": "Toy Poodle", "kind": "breed", "parents": []},
    "maltipoo": {"name": "Maltipoo", "kind": "designer", "parents": ["maltese", "toy_poodle"]},
}
DOMAINS = {"fci.be": "FCI", "ncbi.nlm.nih.gov": "PubMed"}

GOOD = {
    "id": "maltese",
    "status": "verified",
    "reviewed_by": "Tester",
    "reviewed_on": "2026-12-20",
    "sources": {"fci": {"title": "FCI standard", "url": "https://www.fci.be/en/nomenclature/MALTESE-65.html"}},
    "facts": {
        "weight_kg": {"value": [3, 4], "src": ["fci"]},
        "energy": {"value": "moderate", "src": ["fci"]},
        "origin": {"value": "Central Mediterranean", "src": ["fci"]},
    },
    "health": [{"condition": "Patellar luxation", "note": "Commonly reported.", "src": ["fci"]}],
    "fun_facts": [],
}


def errs(doc):
    return bf.validate(doc, KNOWN, DOMAINS, filename=doc.get("id"))


class ValidateTest(unittest.TestCase):
    def test_good_verified_file(self):
        self.assertEqual(errs(GOOD), [])

    def test_trusted_domain_matching(self):
        self.assertTrue(bf.is_trusted("https://pubmed.ncbi.nlm.nih.gov/123/", DOMAINS))
        self.assertFalse(bf.is_trusted("http://www.fci.be/x", DOMAINS))  # https only
        self.assertFalse(bf.is_trusted("https://fci.be.evil.com/x", DOMAINS))
        self.assertFalse(bf.is_trusted("https://notfci.be/x", DOMAINS))

    def test_untrusted_source_blocks_verified_but_not_draft(self):
        doc = copy.deepcopy(GOOD)
        doc["sources"]["wikidata"] = {"title": "Wikidata", "url": "https://www.wikidata.org/wiki/Q1"}
        doc["facts"]["weight_kg"]["src"] = ["wikidata"]
        self.assertTrue(any("not on trusted_sources" in e for e in errs(doc)))
        doc["status"] = "draft"
        self.assertEqual(errs(doc), [])

    def test_every_fact_needs_a_known_source(self):
        doc = copy.deepcopy(GOOD)
        doc["facts"]["energy"]["src"] = []
        doc["health"][0]["src"] = ["nope"]
        e = errs(doc)
        self.assertTrue(any("energy: cite at least one source" in x for x in e))
        self.assertTrue(any("unknown source 'nope'" in x for x in e))

    def test_value_checks(self):
        doc = copy.deepcopy(GOOD)
        doc["facts"]["weight_kg"]["value"] = [4, 3]
        doc["facts"]["energy"]["value"] = "very high"
        doc["facts"]["lifespan_years"] = {"value": [12, 40], "src": ["fci"]}
        doc["facts"]["colour"] = {"value": "white", "src": ["fci"]}
        e = " | ".join(errs(doc))
        for needle in ("weight_kg: value must be [min, max]", "energy: value must be one of",
                       "lifespan_years: [12, 40] is outside", "unknown fact 'colour'"):
            self.assertIn(needle, e)

    def test_verified_needs_reviewer_and_known_id(self):
        doc = copy.deepcopy(GOOD)
        doc["reviewed_by"] = None
        doc["id"] = "dragon"
        e = bf.validate(doc, KNOWN, DOMAINS, filename="maltese")
        self.assertTrue(any("reviewed_by" in x for x in e))
        self.assertTrue(any("unknown breed id" in x for x in e))
        self.assertTrue(any("does not match file name" in x for x in e))


class CopyCheckTest(unittest.TestCase):
    def test_flags_eight_word_runs_from_extracted_and_cached_pages(self):
        import tempfile

        src = "The breed was once the favourite hunting dog of the local nobility in the hills."
        doc = {"id": "zz_test", "_extracted": {"akc_text": {"history": src}},
               "facts": {"temperament": {"value": "Calm and loyal", "src": ["akc"]}},
               "fun_facts": [{"text": "It was once the favourite hunting dog of the local nobility.", "src": ["akc"]},
                             {"text": "Nobles in the hills liked to hunt with it.", "src": ["akc"]}],
               "health": [{"condition": "x", "note": src, "src": ["akc"]}]}  # health is not checked
        with tempfile.TemporaryDirectory() as d:
            errs = bf.copied_runs(doc, cache=Path(d))
            self.assertEqual(len(errs), 1)
            self.assertTrue(errs[0].startswith("fun_facts[0]"))
            # A cached AKC page counts too, including text inside its JSON attribute.
            (Path(d) / "akc").mkdir()
            attr = "{&quot;h&quot;:&quot;&lt;p&gt;nobles in the hills liked to hunt with it daily&lt;/p&gt;&quot;}"
            (Path(d) / "akc" / "zz_test.html").write_text(f'<div data-js-props="{attr}"></div>')
            self.assertEqual(len(bf.copied_runs(doc, cache=Path(d))), 2)

    def test_colour_lists_are_not_copies(self):
        import tempfile

        doc = {"id": "zz_test", "_extracted": {"fci": "Colour: black and tan, blue and tan, red, wheaten or grizzle."},
               "facts": {"coat": {"value": "Wiry; black and tan, blue and tan, red or wheaten", "src": ["fci"]}}}
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(bf.copied_runs(doc, cache=Path(d)), [])


class BuildTest(unittest.TestCase):
    def test_only_verified_ship_and_designers_listed(self):
        draft = copy.deepcopy(GOOD) | {"id": "toy_poodle", "status": "draft"}
        out = bf.app_payload([GOOD, draft], KNOWN)
        self.assertEqual(list(out["breeds"]), ["maltese"])
        self.assertNotIn("reviewed_by", out["breeds"]["maltese"])
        self.assertEqual(out["designers"], {"maltipoo": ["maltese", "toy_poodle"]})

    def test_model_coverage_counts_designers_and_flags_thin(self):
        import json, tempfile
        known = {"a": {"kind": "breed", "parents": []}, "b": {"kind": "breed", "parents": []},
                 "ab": {"kind": "designer", "parents": ["a", "b"]}, "c": {"kind": "breed", "parents": []}}
        rich = {f: {"value": "x", "src": ["s"]} for f in ("origin", "coat", "temperament", "bred_for")}
        docs = [{"id": "a", "status": "verified", "facts": rich, "fun_facts": [{"text": "t", "src": ["s"]}]},
                {"id": "b", "status": "verified", "facts": {"origin": rich["origin"]}, "fun_facts": []},
                {"id": "c", "status": "draft", "facts": rich}]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "labels.json"
            path.write_text(json.dumps({"labels": [{"id": i} for i in ("a", "b", "ab", "c")]}))
            out = "\n".join(bf.model_coverage(docs, known, path))
        self.assertIn("3 / 4 model classes have facts (75%", out)
        self.assertIn("BELOW TARGET", out)
        self.assertIn("no facts: c", out)
        self.assertIn("thin (< 4 facts or no fun fact): b", out)
        self.assertIn("no fine-tuned model", bf.model_coverage(docs, known, Path("/nonexistent"))[0])

    def test_priority_ids_exist(self):
        known = bf.known_breeds()
        self.assertEqual([i for i in bf.PRIORITY if i not in known], [])
        self.assertEqual(len(bf.PRIORITY), len(set(bf.PRIORITY)))


class PrefillTest(unittest.TestCase):
    ROW = {
        "b": {"value": "http://www.wikidata.org/entity/Q1"},
        "bLabel": {"value": "Maltese"},
        "mmin": {"value": "3"}, "mmax": {"value": "4"},
        "hmin": {"value": "0.2"}, "hmax": {"value": "0.25"},
        "origins": {"value": "Malta|Italy"},
        "wiki": {"value": "https://en.wikipedia.org/wiki/Maltese_dog"},
    }

    def test_prefill_cites_wikidata_and_never_overwrites(self):
        doc = bf.skeleton("maltese")
        doc["facts"]["weight_kg"] = {"value": [3, 3.5], "src": ["fci"]}
        bf.prefill_doc(doc, self.ROW)
        self.assertEqual(doc["facts"]["weight_kg"]["value"], [3, 3.5])  # human value kept
        self.assertEqual(doc["facts"]["height_cm"], {"value": [20, 25], "src": ["wikidata"]})
        self.assertEqual(doc["facts"]["origin"]["value"], "Italy, Malta")
        self.assertIn("wikidata", doc["sources"])
        # A pre-filled file cannot be marked verified until the wikidata citations are replaced.
        doc |= {"status": "verified", "reviewed_by": "x", "reviewed_on": "2026-12-20"}
        doc["sources"]["fci"] = {"title": "FCI", "url": "https://www.fci.be/x"}
        self.assertTrue(any("not on trusted_sources" in e for e in errs(doc)))

    def test_match_by_label_and_alias(self):
        rows = [{"b": {"value": "x/Q2"}, "bLabel": {"value": "Maltese dog"}},
                {"b": {"value": "x/Q3"}, "bLabel": {"value": "Something"}, "alts": {"value": "Toy Poodle|Other"}}]
        m = bf.match_wikidata(rows, KNOWN)
        self.assertEqual(m["maltese"]["b"]["value"], "x/Q2")
        self.assertEqual(m["toy_poodle"]["b"]["value"], "x/Q3")


if __name__ == "__main__":
    unittest.main()
