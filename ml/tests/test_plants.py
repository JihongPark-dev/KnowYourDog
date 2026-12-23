import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import plants as P  # noqa: E402

BASE = "/pet-care/aspca-poison-control/toxic-and-non-toxic-plants/"


def row(slug, name, alts="", sci="", fam=""):
    return (f'<span class="field-content"><a href="{BASE}{slug}">{name}</a> ({alts}) | '
            f"<b>Scientific Names:</b> <i>{sci}</i> | <b>Family:</b> {fam} </span>")


LIST = ("<h2>Primary Nav Menu</h2><h2>Plants Toxic to Dogs</h2>"
        + row("sago-palm", "Sago Palm", "Coontie Palm, Cardboard Palm", "Cycas revoluta", "Cycadaceae")
        + row("aloe", "Aloe", "", "Aloe vera", "Liliaceae")
        + "<h2>Plants Non-Toxic to Dogs</h2>"
        + row("spider-plant", "Spider Plant", "Ribbon Plant", "Chlorophytum comosum", "Liliaceae")
        + row("easter-lily", "Easter Lily", "", "Lilium longiflorum", "Liliaceae")
        + "<h2>Our Partnerships</h2>")


def field(label, value):
    return f'<span class="label-inline-format-label">{label}:</span><span class="values"> {value}</span>'


def page(name, tox, signs=None, principles=None, alts=""):
    s = f"<!-- final-url: https://www.aspca.org{BASE}x -->\n<h1>{name}</h1>"
    s += field("Additional Common Names", alts) + field("Toxicity", tox)
    if principles:
        s += field("Toxic Principles", principles)
    if signs:
        s += field("Clinical Signs", signs)
    return s


class ParseTest(unittest.TestCase):
    def test_list_sections_and_fields(self):
        rows = P.parse_list(LIST)
        self.assertEqual([r["dogs"] for r in rows], ["toxic", "toxic", "non_toxic", "non_toxic"])
        self.assertEqual(rows[0]["other_names"], ["Coontie Palm", "Cardboard Palm"])
        self.assertEqual(rows[0]["scientific"], "Cycas revoluta")
        self.assertEqual(rows[1]["other_names"], [])

    def test_list_needs_both_sections(self):
        with self.assertRaises(ValueError):
            P.parse_list("<h2>Plants Toxic to Dogs</h2>")

    def test_plant_species(self):
        p = P.parse_plant(page("Easter Lily", "Non-Toxic to Dogs, Toxic to Cats, Non-Toxic to Horses"))
        self.assertEqual(p["species"], {"dogs": "non_toxic", "cats": "toxic", "horses": "non_toxic"})

    def test_separate_non_toxicity_field(self):
        html = ("<h1>Tiger Lily</h1>" + field("Toxicity", "Toxic to Cats")
                + field("Non-Toxicity", "Non-Toxic to Dogs, Non-Toxic to Horses"))
        self.assertEqual(P.parse_plant(html)["species"], {"cats": "toxic", "dogs": "non_toxic", "horses": "non_toxic"})

    def test_glossary_terms(self):
        g = {"depression": "low energy", "cns depression": "very drowsy", "melena": "black, tarry stool"}
        got = P.glossary_terms("Vomiting, CNS depression, melena, depression.", g)
        self.assertEqual([t["term"] for t in got], ["cns depression", "melena", "depression"])
        self.assertEqual(P.glossary_terms("Hypersalivation", {"salivation": "drooling"}), [])


class AssembleTest(unittest.TestCase):
    def pages(self, **over):
        pages = {
            BASE + "sago-palm": page("Sago Palm", "Toxic to Dogs, Toxic to Cats, Toxic to Horses",
                                     "Vomiting, melena, liver failure, death.", "Cycasin",
                                     "Coontie Palm, Cardboard Palm"),
            BASE + "aloe": page("Aloe", "Toxic to Dogs, Toxic to Cats", "Vomiting, lethargy, diarrhea.", "Saponins"),
            BASE + "spider-plant": page("Spider Plant", "Non-Toxic to Dogs, Non-Toxic to Cats", alts="Ribbon Plant"),
            BASE + "easter-lily": page("Easter Lily", "Non-Toxic to Dogs, Toxic to Cats"),
        }
        pages.update(over)
        return {k: v for k, v in pages.items() if v is not None}

    def test_merge(self):
        entries, errors, _ = P.assemble(P.parse_list(LIST), self.pages(), {"melena": "black, tarry stool"})
        self.assertEqual(errors, [])
        by = {e["id"]: e for e in entries}
        sago = by["sago_palm"]
        self.assertTrue(sago["serious"])
        self.assertEqual(sago["signs"], "Vomiting, melena, liver failure, death.")
        self.assertEqual(sago["terms"], [{"term": "melena", "plain": "black, tarry stool"}])
        self.assertFalse(by["aloe"]["serious"])
        self.assertEqual(by["easter_lily"]["also_toxic_to"], ["cats"])
        self.assertNotIn("signs", by["spider_plant"])
        self.assertEqual(by["spider_plant"]["other_names"], ["Ribbon Plant"])

    def test_conflict_and_missing_page_are_errors(self):
        pages = self.pages(**{BASE + "aloe": page("Aloe", "Non-Toxic to Dogs"), BASE + "easter-lily": None})
        entries, errors, _ = P.assemble(P.parse_list(LIST), pages, {})
        self.assertEqual(len(errors), 2)
        self.assertEqual({e["id"] for e in entries}, {"sago_palm", "spider_plant"})


if __name__ == "__main__":
    unittest.main()
