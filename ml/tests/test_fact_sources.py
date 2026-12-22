"""Run: ml/.venv/bin/python -m unittest discover -s ml/tests (offline: no network)."""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import fact_sources as fs  # noqa: E402

STD = """ORIGIN: Madagascar.
PATRONAGE: France.
UTILIZATION: Companion dog.
BRIEF HISTORICAL SUMMARY: Introduced to France long before 1970.
BEHAVIOUR / TEMPERAMENT: Of a happy temperament, stable.
HEAD: Short.
COAT
Hair: Very soft.
SIZE AND WEIGHT:
Height at withers: Males: 26-28 cm, tolerance of 2 cm above. Females: 23-25 cm.
Weight: Males: From 4 kg to a maximum of 6 kg. Females: From 3,5 kg to a maximum of 5 kg.
FAULTS: Any departure."""


class ParseTest(unittest.TestCase):
    def test_sections(self):
        s = fs.fci_sections(STD)
        self.assertEqual(s["ORIGIN"], "Madagascar.")
        self.assertEqual(s["UTILIZATION"], "Companion dog.")
        self.assertEqual(s["TEMPERAMENT"], "Of a happy temperament, stable.")
        self.assertIn("4 kg", s["SIZE AND WEIGHT"])
        self.assertNotIn("Any departure", s["SIZE AND WEIGHT"])

    def test_ranges(self):
        self.assertEqual(fs.parse_ranges("Males from 21–25 cm. Females from 20–23 cm.", "cm"), [(21, 25), (20, 23)])
        self.assertEqual(fs.parse_ranges("From 3,5 kg to a maximum of 5 kg", "kg"), [(3.5, 5)])
        self.assertEqual(fs.parse_ranges("Height at the withers: 25 to 29 cm.", "cm"), [(25, 29)])
        self.assertEqual(fs.parse_ranges("Weight: Approximately 5 kg", "kg"), [])

    def test_size_single_values(self):
        self.assertEqual(fs.parse_size("Height at the withers: Dogs : 67 cm, bitches : 61 cm. There is a tolerance of 3 cm more or less.", "cm"), [61, 67])
        self.assertEqual(fs.parse_size("Males: at least 80 cm, should not exceed 90 cm. Females: at least 72 cm, should not exceed 84 cm.", "cm"), [72, 90])
        self.assertEqual(fs.parse_size("Ideal Height at the withers: 25 cms to 30 cms. Weight: Being the equivalent of 1 kg to each 5 cms in height.", "kg"), None)
        self.assertEqual(fs.parse_size("Ideal Height at the withers: 25 cms to 30 cms.", "cm"), [25, 30])
        self.assertEqual(fs.parse_size("Males 37 cm Females 35,5 cm. More than 2 1/2 cm above or below these heights highly undesirable.", "cm"), [35.5, 37])
        self.assertEqual(fs.parse_size("Toy 24-28 cm. Dwarf 28-35 cm. Medium 35-45 cm. Standard 45-60 cm.", "cm"), None)
        self.assertEqual(fs.parse_size("Weight: Males: about 40 kg. Females: about 32 kg.", "kg"), [32, 40])
        self.assertEqual(fs.parse_size("Weight approximately 13 - 14, 5 kg", "kg"), [13, 14.5])
        self.assertEqual(fs.parse_size("Weight: Up to 3,2 kg.", "kg"), None)
        self.assertEqual(fs.parse_size("Males 63, 5 to 68,5 cm (25 to 27 ins); Females 58 to 63, 5 cm (23 to 25 ins).", "cm"), [58, 68.5])
        self.assertEqual(fs.parse_size("The height at withers should be from 20 – 28 cm, length ... preferably 2.5 to 5 cm less.", "cm"), [20, 28])
        self.assertEqual(fs.parse_size("Weight: Dogs: over 30 kg when height at withers is ca 60 cm. Bitches: about 25 kg when height at withers is ca 56 cm.", "kg"), None)
        self.assertEqual(fs.parse_size("Height at the withers: Not more than 27 cm.", "cm"), None)
        self.assertEqual(fs.parse_size("Weight: Approximately 5 kg, in proportion with the size.", "kg"), [5, 5])

    def test_size_plus_minus(self):
        self.assertEqual(fs.parse_size("Height at the withers: Wolfsspitz/Keeshond: 49 ± 6 cm .", "cm"), [43, 55])
        self.assertEqual(fs.parse_size("German Toy Spitz/Pomeranian: 21 cm ± 3 cm.", "cm"), [18, 24])

    def test_ckc_sections_whitelist(self):
        page = ('<meta property="og:description" content="A scent hound &amp; friend." />'
                '<h3 class="ckc-text-body-heading-lg x">Origin</h3> <div class="y"><p>From <b>England</b>.</p></div>'
                '<h3 class="ckc-text-body-heading-lg x">Beagle Club Of Canada</h3> <div class="y">Learn more</div>'
                '<h3 class="ckc-text-body-heading-lg x">Training, Socialization &amp; Breed Specific Traits</h3>'
                ' <div class="y"><p>Keep on lead.</p></div>')
        s = fs.ckc_sections(page)
        self.assertEqual(s["Summary"], "A scent hound & friend.")
        self.assertEqual(s["Origin"], "From England .")
        self.assertIn("Training, Socialization & Breed Specific Traits", s)
        self.assertEqual(len(s), 3)  # club name is not a section

    def test_ckc_match_aliases(self):
        known = {b: {"name": b.replace("_", " ")} for b in ("akita", "american_akita", "malinois", "groenendael")}
        idx = {"akita": "u/akita/", "japanese-akita": "u/japanese-akita/", "belgian-shepherd-dog": "u/bsd/"}
        m = fs.ckc_match(idx, known)
        self.assertEqual(m["akita"], "u/japanese-akita/")  # CKC "Akita" is the American type
        self.assertEqual(m["american_akita"], "u/akita/")
        self.assertEqual(m["malinois"], m["groenendael"])

    def test_akc_measures_and_levels(self):
        self.assertEqual(fs.parse_akc_measure("20-25 inches (male), 20-23 inches (female)", "inch", 2.54), [50.8, 63.5])
        self.assertEqual(fs.parse_akc_measure("50-60 pounds (male), 40-55 pounds (female)", "pound", 0.4536), [18.1, 27.2])
        self.assertIsNone(fs.parse_akc_measure("Up to 7 pounds", "pound", 0.4536))
        self.assertIsNone(fs.parse_akc_measure("12 inches", "inch", 2.54))  # single value is not a range
        self.assertEqual([fs.akc_level(s) for s in (1, 2, 3, 4, 5, 0, None)],
                         ["low", "low", "moderate", "high", "high", None, None])

    def test_akc_fills_gaps_only(self):
        akc = {"url": "https://www.akc.org/dog-breeds/x/", "lifespan_years": [12, 14], "height_cm": [50.8, 63.5],
               "weight_kg": None, "levels": {"energy": "high", "barking": "low"}, "text": {"Summary": "S"}}
        doc = {"id": "x", "status": "verified", "sources": {},
               "facts": {"energy": {"value": "moderate", "src": ["rkc"], "auto": True}}}
        fs.autofill_doc(doc, None, None, "X", fill_only=True, akc=akc)
        f = doc["facts"]
        self.assertEqual(f["energy"]["value"], "moderate")  # RKC value kept
        self.assertEqual(f["barking"], {"value": "low", "src": ["akc"], "auto": True})
        self.assertEqual(f["lifespan_years"]["value"], [12, 14])
        self.assertNotIn("height_cm", f)  # no sizes on verified files
        self.assertIn("akc", doc["sources"])
        self.assertEqual(doc["_extracted"]["akc_text"], {"Summary": "S"})

    def test_rkc_split_dna_test(self):
        page = "<p>DNA Test for</p><a>Progressive retinal atrophy (prcd-PRA)</a><span>- Find a list of tested dogs</span>"
        with mock.patch.object(fs, "get", return_value=page):
            self.assertEqual(fs.rkc_facts("x", "u")["health_tests"], ["DNA Test for Progressive retinal atrophy (prcd-PRA)"])

    def test_rkc_fields(self):
        page = "<div><span>Exercise</span><svg>x</svg><p>Up to 30 minutes per day</p><span>Sheds</span><p>No</p>" \
               "<a>Eye testing using the BVA/KC/ISDS Eye Scheme</a></div>"
        lines = [l.strip() for l in fs.strip_tags(page).split("\n") if l.strip()]
        self.assertEqual(lines[:2], ["Exercise", "Up to 30 minutes per day"])
        self.assertNotIn("x", lines)  # svg content dropped


class AutofillTest(unittest.TestCase):
    FCI = {"url": "https://www.fci.be/Nomenclature/Standards/283g09-en.pdf", "title": "FCI breed standard No. 283",
           "origin": "Madagascar (breed patronage: France)", "bred_for": "Companion dog",
           "height_cm": [23, 28], "weight_kg": None, "excerpts": {"coat": "Very soft"}}
    RKC = {"url": "https://www.royalkennelclub.com/x/", "fields": {"Exercise": "Up to 30 minutes per day",
           "Grooming": "Every day", "Sheds": "Yes"}, "health_tests": ["Eye testing using the BVA/KC/ISDS Eye Scheme"]}

    def test_fills_missing_replaces_wikidata_keeps_human(self):
        doc = {"id": "coton_de_tulear", "status": "draft",
               "sources": {"wikidata": {"title": "w", "url": "https://www.wikidata.org/wiki/Q1"}},
               "facts": {"height_cm": {"value": [20, 30], "src": ["wikidata"]},
                         "bred_for": {"value": "Lap dog", "src": ["akc"]}}}
        got = fs.autofill_doc(doc, self.FCI, self.RKC, "Coton de Tulear")
        f = doc["facts"]
        self.assertEqual(f["height_cm"], {"value": [23, 28], "src": ["fci"], "auto": True})  # wikidata replaced
        self.assertEqual(f["bred_for"]["value"], "Lap dog")  # human value kept
        self.assertEqual(f["energy"]["value"], "low")
        self.assertEqual(f["grooming"]["value"], "high")
        self.assertNotIn("shedding", f)  # "Yes" is left for the reviewer
        self.assertNotIn("wikidata", doc["sources"])
        self.assertIn("health", got)
        self.assertEqual(doc["_extracted"]["fci"], {"coat": "Very soft"})

    def test_rerun_replaces_machine_values_and_stale_health(self):
        doc = {"id": "x", "status": "draft", "sources": {},
               "facts": {"origin": {"value": "Old junk", "src": ["fci"], "auto": True}},
               "health": [{"condition": "c", "note": "junk", "src": ["rkc"], "auto": True}]}
        fs.autofill_doc(doc, self.FCI, dict(self.RKC, health_tests=[]), "X")
        self.assertEqual(doc["facts"]["origin"]["value"], "Madagascar (breed patronage: France)")
        self.assertEqual(doc["health"], [])  # stale machine entry dropped, nothing valid to replace it

    def test_fill_only_adds_missing_never_replaces_or_sizes(self):
        doc = {"id": "x", "status": "verified", "sources": {},
               "facts": {"origin": {"value": "Old", "src": ["fci"], "auto": True}},
               "health": [{"condition": "c", "note": "kept", "src": ["rkc"], "auto": True}]}
        fs.autofill_doc(doc, self.FCI, self.RKC, "X", fill_only=True)
        self.assertEqual(doc["facts"]["origin"]["value"], "Old")  # existing machine value kept
        self.assertNotIn("height_cm", doc["facts"])  # sizes on verified files need a human
        self.assertEqual(doc["facts"]["energy"]["value"], "low")  # missing value added
        self.assertEqual(doc["health"][0]["note"], "kept")
        self.assertIn("rkc", doc["sources"])

    def test_single_value_size_not_filled(self):
        doc = {"id": "x", "status": "draft", "sources": {}, "facts": {}}
        fs.autofill_doc(doc, dict(self.FCI, height_cm=[28.0, 28.0]), None, "X")
        self.assertNotIn("height_cm", doc["facts"])

    def test_misspelt_heading_is_cut(self):
        t = "ORIGIN: Great-Britain.\nDATE OF PUBLICATION OF THE OFFICAL VALID STANDARD: 24.06.1987.\nUTILIZATION: Sheepdog."
        s = fs.fci_sections(t)
        self.assertEqual(s["ORIGIN"], "Great-Britain.")
        self.assertEqual(s["UTILIZATION"], "Sheepdog.")


if __name__ == "__main__":
    unittest.main()
