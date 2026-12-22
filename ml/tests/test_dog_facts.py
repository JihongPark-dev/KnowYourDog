import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import dog_facts as df

PAGE = {
    "url": "https://www.akc.org/expert-advice/health/do-dogs-sweat/",
    "title": "Do Dogs Sweat?",
    "text": "Dogs do sweat, mainly through the merocrine glands located in their paw pads.\n"
            "Panting is the primary way dogs cool themselves down.",
}
DOMAINS = ["akc.org"]


def fact(**kw):
    f = {
        "id": "dogs_sweat_through_paw_pads",
        "topic": "body",
        "text": "Dogs sweat a little, mostly through glands in their paw pads; panting does most of the cooling.",
        "source": {"title": PAGE["title"], "url": PAGE["url"]},
        "evidence": "Dogs do sweat, mainly through the merocrine glands located in their paw pads.",
        "status": "verified",
    }
    f.update(kw)
    return f


class ValidateFact(unittest.TestCase):
    def test_good_fact(self):
        self.assertEqual(df.validate_fact(fact(), DOMAINS, PAGE), ([], []))

    def test_evidence_must_be_on_page(self):
        errs, _ = df.validate_fact(fact(evidence="Dogs sweat a lot through their tongues, like people do."),
                                   DOMAINS, PAGE)
        self.assertTrue(any("evidence" in e for e in errs))

    def test_evidence_normalizes_quotes_and_space(self):
        page = dict(PAGE, text="It\u2019s true:   dogs do sweat through their paw pads, a little.")
        errs, _ = df.validate_fact(fact(evidence="It's true: dogs do sweat through their paw pads"), DOMAINS, page)
        self.assertEqual(errs, [])

    def test_text_may_not_copy_page(self):
        errs, _ = df.validate_fact(
            fact(text="Dogs do sweat, mainly through the merocrine glands located in their paw pads."), DOMAINS, PAGE)
        self.assertTrue(any("copies" in e for e in errs))

    def test_untrusted_source(self):
        errs, _ = df.validate_fact(fact(source={"title": "x", "url": "https://example.com/dogs"}), DOMAINS, PAGE)
        self.assertTrue(any("trusted" in e for e in errs))

    def test_length_and_punctuation(self):
        errs, _ = df.validate_fact(fact(text="Dogs sweat"), DOMAINS, PAGE)
        self.assertTrue(any("length" in e for e in errs))
        self.assertTrue(any("end with" in e for e in errs))

    def test_uncached_page_is_a_blocker(self):
        errs, blockers = df.validate_fact(fact(), DOMAINS, None)
        self.assertEqual(errs, [])
        self.assertEqual(len(blockers), 1)


class Extract(unittest.TestCase):
    def test_akc_article_body_only(self):
        html_page = ('<html><head><meta property="og:title" content="Do Dogs Sweat? &amp; More" /></head>'
                     '<body><p>Menu text</p><div class="article-body"><h2>Paws</h2><p>Dogs <b>do</b> sweat.</p>'
                     '<script>var x = 1;</script><ul><li>Pads</li></ul></div>'
                     '<div class="related-content"><p>Other story</p></div></body></html>')
        title, text = df.extract(html_page)
        self.assertEqual(title, "Do Dogs Sweat? & More")
        self.assertEqual(text, "Paws\nDogs do sweat.\nPads")

    def test_slug(self):
        self.assertEqual(df.slug("https://www.akc.org/expert-advice/health/do-dogs-sweat/"),
                         "www_akc_org_expert_advice_health_do_dogs_sweat")


class Build(unittest.TestCase):
    def test_interleave_rotates_topics(self):
        facts = [{"id": f"b{i}", "topic": "body"} for i in range(3)] + [{"id": "s0", "topic": "senses"}]
        self.assertEqual([f["id"] for f in df.interleave(facts)], ["b0", "s0", "b1", "b2"])


if __name__ == "__main__":
    unittest.main()
