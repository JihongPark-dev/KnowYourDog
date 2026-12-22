import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kyd_ml import behavior_guide as bg
from kyd_ml import dog_facts as df

URL = "https://www.akc.org/expert-advice/training/why-you-shouldnt-stare-down-a-dog/"
PAGE_TEXT = ("Staring is a sign of aggression in the dog world, so a direct stare can make a dog feel threatened.\n"
             "Reward calm behavior with treats and praise so your dog learns that good things happen.")
DOMAINS = ["akc.org"]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name)
        (self.cache / (df.slug(URL) + ".json")).write_text(
            '{"url": "%s", "title": "Why You Shouldn\'t Stare", "text": %s}' % (URL, __import__("json").dumps(PAGE_TEXT)))

    def tearDown(self):
        self.tmp.cleanup()


def do_item(**kw):
    f = {"id": "dont_stare_down_a_dog", "kind": "dont", "topic": "body_language",
         "title": "Don't stare a dog in the eyes",
         "why": "To a dog a hard, direct look reads as a threat, which can leave it nervous or defensive.",
         "source": {"title": "Why You Shouldn't Stare", "url": URL},
         "evidence": ["Staring is a sign of aggression in the dog world"], "status": "verified"}
    f.update(kw)
    return f


def tip(**kw):
    f = {"id": "reward_calm_behavior", "goal": "rewards_basics", "title": "Reward calm moments",
         "life_stages": ["puppy", "adult"],
         "summary": "Pay your dog for being calm so calm becomes the behavior it offers most often.",
         "steps": ["Keep small treats handy around the house.", "When your dog settles quietly, praise softly and drop a treat."],
         "mistakes": ["Only paying attention when the dog is noisy."],
         "source": {"title": "Why You Shouldn't Stare", "url": URL},
         "evidence": ["Reward calm behavior with treats and praise"], "status": "verified"}
    f.update(kw)
    return f


class Aversive(unittest.TestCase):
    def test_flags_aversive_methods(self):
        self.assertTrue(bg.aversive_uses("Use a shock collar when he barks."))
        self.assertTrue(bg.aversive_uses("Do an alpha roll to show who is boss."))
        self.assertTrue(bg.aversive_uses("Yell at the dog when it jumps."))

    def test_negated_uses_are_fine(self):
        self.assertEqual(bg.aversive_uses("Never hit your dog."), [])
        self.assertEqual(bg.aversive_uses("Avoid punishment; reward the behavior you want."), [])
        self.assertEqual(bg.aversive_uses("Redirect instead of yelling at the dog."), [])


class Validate(Base):
    def test_good_items(self):
        self.assertEqual(bg.validate_do(do_item(), DOMAINS, self.cache), ([], []))
        self.assertEqual(bg.validate_tip(tip(), DOMAINS, self.cache), ([], []))

    def test_dont_may_name_the_aversive(self):
        f = do_item(id="dont_hit", topic="punishment", title="Don't hit your dog",
                    why="Hitting a dog teaches fear, not manners, and can make a dog defensive or aggressive.")
        errs, _ = bg.validate_do(f, DOMAINS, self.cache)
        self.assertFalse(any("D-021" in e for e in errs))

    def test_do_may_not_recommend_aversives(self):
        f = do_item(kind="do", title="Use a prong collar on pullers",
                    why="A prong collar on walks stops pulling quickly, so the dog learns fast.")
        errs, _ = bg.validate_do(f, DOMAINS, self.cache)
        self.assertTrue(any("D-021" in e for e in errs))

    def test_tip_may_not_recommend_aversives(self):
        errs, _ = bg.validate_tip(tip(steps=["Say no firmly.", "Give a leash correction when the dog pulls ahead."]),
                                  DOMAINS, self.cache)
        self.assertTrue(any("D-021" in e for e in errs))

    def test_evidence_must_be_on_page(self):
        errs, _ = bg.validate_do(do_item(evidence=["Dogs love being stared at by strangers all day"]), DOMAINS, self.cache)
        self.assertTrue(any("evidence" in e for e in errs))

    def test_copy_check_covers_steps(self):
        errs, _ = bg.validate_tip(
            tip(steps=["Reward calm behavior with treats and praise so your dog learns.", "Repeat daily."]),
            DOMAINS, self.cache)
        self.assertTrue(any("copies" in e for e in errs))

    def test_tip_shape(self):
        errs, _ = bg.validate_tip(tip(goal="mind_control", life_stages=["kitten"], steps=["Only one step."]),
                                  DOMAINS, self.cache)
        self.assertTrue(any("goal" in e for e in errs))
        self.assertTrue(any("life_stages" in e for e in errs))
        self.assertTrue(any("steps" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
