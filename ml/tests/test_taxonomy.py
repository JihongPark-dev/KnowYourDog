"""Run: ml/.venv/bin/python -m unittest discover -s ml/tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml.build_manifest import split_for  # noqa: E402
from kyd_ml.taxonomy import Taxonomy, normalize  # noqa: E402


class TaxonomyTest(unittest.TestCase):
    def setUp(self):
        self.t = Taxonomy()

    def test_normalize(self):
        self.assertEqual(normalize("Maltese_dog"), "maltese")
        self.assertEqual(normalize("Coton de Tuléar"), "coton de tulear")
        self.assertEqual(normalize("english toy terrier (black &tan) dog"), "english toy terrier black and tan")

    def test_same_breed_across_sources(self):
        cases = {
            # Stanford / ImageNet, FCI folder, dog.ceo folder, Oxford file stem
            "cavalier": ["Blenheim spaniel", "cavalier king charles spaniel dog", "spaniel-blenheim"],
            "yorkshire_terrier": ["Yorkshire terrier", "yorkshire terrier dog", "terrier-yorkshire", "yorkshire terrier"],
            "coton_de_tulear": ["coton de tulear dog", "cotondetulear"],
            "bichon_frise": ["bichon frise dog", "frise-bichon"],
            "pembroke_welsh_corgi": ["Pembroke", "welsh corgi (pembroke) dog", "pembroke"],
            "vizsla": ["vizsla", "hungarian short-haired pointer (vizsla) dog"],
            "german_shorthaired_pointer": ["German short-haired pointer", "german short- haired pointing dog", "pointer-german", "german shorthaired"],
            "norwegian_buhund": ["norwegian buhund dog", "buhund-norwegian"],
            "labradoodle": ["labradoodle"],
            "american_pit_bull_terrier": ["american pit bull terrier", "pitbull"],
        }
        for bid, raws in cases.items():
            for raw in raws:
                self.assertEqual(self.t.resolve(raw, allow_auto=False), bid, raw)

    def test_skips(self):
        for raw in ["dingo", "dhole", "african-wild", "mix", "poodle dog", "poodle-medium", "belgian shepherd dog"]:
            self.assertIsNone(self.t.resolve(raw), raw)

    def test_designer_parents_exist(self):
        m = self.t.breeds["maltipoo"]
        self.assertEqual(m.kind, "designer")
        self.assertEqual(m.parents, ("maltese", "toy_poodle"))

    def test_auto_class(self):
        bid = self.t.resolve("azawakh dog")
        self.assertEqual(bid, "azawakh")
        self.assertEqual(self.t.breeds[bid].origin, "auto")

    def test_catalog_breeds_join_only_when_asked(self):
        from kyd_ml.taxonomy import Taxonomy as T

        full = T(catalog=True)
        self.assertEqual(full.resolve("Cirneco dell'Etna", allow_auto=False), "cirneco_delletna")
        self.assertEqual(full.resolve("Deutsch Drahthaar", allow_auto=False), "german_wirehaired_pointer")
        self.assertEqual(full.resolve("Cavalier King Charles Spaniel", allow_auto=False), "cavalier")  # built-ins win
        self.assertIsNone(full.resolve("german spitz", allow_auto=False))  # still skipped: ambiguous label
        self.assertIn("Ca de Bestiar", full.breeds["majorca_shepherd"].commons)
        self.assertNotIn("majorca_shepherd", self.t.breeds)  # default taxonomy unchanged

    def test_fci_folder_names_land_on_catalog_breeds_or_are_dropped(self):
        t = Taxonomy(catalog=True)
        self.assertEqual(t.resolve("italian_segugio"), "segugio_italiano")
        self.assertIsNone(t.resolve("corgi"))  # Pembroke or Cardigan: unknown
        self.assertIsNone(t.resolve("pinscher"))
        self.assertEqual(t.resolve("miniature_pinscher"), "miniature_pinscher")

    def test_free_licence_filter_rejects_nc_and_nd(self):
        from kyd_ml.fetch_wikimedia import is_free

        for ok in ["CC BY-SA 4.0", "CC BY 2.0", "CC0", "Public domain", "CC BY-SA 3.0 de"]:
            self.assertTrue(is_free(ok), ok)
        for bad in ["CC BY-NC 2.0", "CC BY-NC-SA 3.0", "CC BY-ND 4.0", "Attribution-NonCommercial", "GFDL"]:
            self.assertFalse(is_free(bad), bad)

    def test_wikimedia_fill_does_not_count_its_own_photos_twice(self):
        import tempfile

        from kyd_ml.fetch_wikimedia import other_source_counts

        with tempfile.TemporaryDirectory() as d:
            m = Path(d) / "manifest.csv"
            self.assertEqual(other_source_counts(m), {})
            m.write_text("path,breed_id,source\na,mudi,fci\nb,mudi,wikimedia\nc,mudi,stanford\nd,pumi,wikimedia\n")
            self.assertEqual(other_source_counts(m), {"mudi": 2})

    def test_split_is_deterministic_and_roughly_80_10_10(self):
        import hashlib

        splits = [split_for(hashlib.md5(str(i).encode()).hexdigest()) for i in range(5000)]
        self.assertEqual(splits, [split_for(hashlib.md5(str(i).encode()).hexdigest()) for i in range(5000)])
        self.assertAlmostEqual(splits.count("test") / 5000, 0.1, delta=0.02)


if __name__ == "__main__":
    unittest.main()


class HashCacheTest(unittest.TestCase):
    def test_cache_reuses_unchanged_files_and_survives_a_cut_off_line(self):
        import os
        import tempfile

        from PIL import Image

        from kyd_ml.build_manifest import HashCache

        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            img = d / "a.jpg"
            Image.new("RGB", (120, 100), (200, 50, 50)).save(img)
            (d / "bad.jpg").write_bytes(b"not an image")
            c = HashCache(d / "cache.csv")
            first = c.info(img, "a.jpg")
            self.assertEqual(first[1:3], (120, 100))
            self.assertEqual(c.info(d / "bad.jpg", "bad.jpg")[3], "")
            c.close()
            with open(d / "cache.csv", "a") as f:
                f.write("half_written.jpg,12")  # a disconnect mid-write
            c = HashCache(d / "cache.csv")
            self.assertEqual(c.info(img, "a.jpg"), first)
            self.assertEqual(c.added, 0)  # read from the cache, not the file
            Image.new("RGB", (130, 100), (0, 0, 0)).save(img)  # file changed: new size → re-read
            os.utime(img, (1, 1))
            self.assertEqual(c.info(img, "a.jpg")[1], 130)
            self.assertEqual(c.added, 1)
            c.close()
            self.assertEqual(HashCache(d / "cache.csv").rows["a.jpg"]["w"], "130")  # new line not glued to the cut one
