import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kyd_ml import breed_catalog as bc  # noqa: E402

BASE = {"dachshund": {"name": "Dachshund", "kind": "breed", "parents": []},
        "pug": {"name": "Pug", "kind": "breed", "parents": []}}
MERGE = {"same": {"mastin espanol": "spanish_mastiff"}, "varieties": {"dachshund long haired": "dachshund"},
         "names": {}, "distinct": []}


def entry(club, name, eid=None, native=None):
    e = {"club": club, "name": name, "url": f"https://{club}.example/{name.replace(' ', '-')}", "id": eid}
    if native:
        e["native"] = native
    return e


class CatalogTest(unittest.TestCase):
    def build(self, entries, merge=MERGE):
        return bc.build_catalog(BASE, entries, merge)

    def test_merges_spelling_rules_and_varieties(self):
        rows, _, problems = self.build([
            entry("akc", "Dachshund", "dachshund"), entry("rkc", "Dachshund Long Haired"),
            entry("akc", "Spanish Mastiff"), entry("fci", "Spanish Mastiff", native="Mastín Español"),
            entry("rkc", "Spaniel Field"), entry("akc", "Field Spaniel"),
        ])
        self.assertEqual(problems, [])
        by = {r["id"]: r for r in rows}
        self.assertEqual(set(by), {"dachshund", "pug", "spanish_mastiff", "field_spaniel"})
        self.assertEqual(set(by["dachshund"]["clubs"]), {"akc", "rkc"})
        self.assertNotIn("aka", by["dachshund"])  # a variety is not another name
        self.assertIn("Mastín Español", by["spanish_mastiff"]["aka"])
        self.assertNotIn("aka", by["field_spaniel"])  # same words, other order

    def test_flags_possible_duplicates_unless_marked_distinct(self):
        es = [entry("akc", "Rafeiro do Alentejo"), entry("fci", "Rafeiro of Alentejo")]
        _, _, problems = self.build(es)
        self.assertTrue(any("possible duplicate" in p for p in problems))
        merge = {**MERGE, "distinct": [["rafeiro_do_alentejo", "rafeiro_of_alentejo"]]}
        _, _, problems = self.build(es, merge)
        self.assertFalse(any("possible duplicate" in p for p in problems))

    def test_title(self):
        self.assertEqual(bc.title("GRAND BLEU DE GASCOGNE"), "Grand Bleu de Gascogne")
        self.assertEqual(bc.spelling_key("Spaniel (Field)"), bc.spelling_key("Field Spaniel Dog"))


if __name__ == "__main__":
    unittest.main()
