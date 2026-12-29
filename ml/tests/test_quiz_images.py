import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kyd_ml import quiz_images as q  # noqa: E402


class QuizImagesTest(unittest.TestCase):
    def test_prompt_for_every_result_breed(self):
        quiz = json.loads(q.QUIZ.read_text(encoding="utf-8"))
        style = json.loads(q.STYLE.read_text(encoding="utf-8"))
        for b in quiz["pool"]:
            p = q.build_prompt(b["name"], "Short, dense coat; black, yellow or liver", style, style["chosen"])
            self.assertIn(b["name"], p)
            self.assertIn("no text", p)
            low = p.lower()
            for banned in ("ghibli", "disney", "pixar", "sanrio", "in the style of"):
                self.assertNotIn(banned, low)

    def test_every_result_breed_has_one_colour_and_the_set_varies(self):
        quiz = json.loads(q.QUIZ.read_text(encoding="utf-8"))
        colors = json.loads(q.COLORS.read_text(encoding="utf-8"))["colors"]
        self.assertEqual(sorted(colors), sorted(b["id"] for b in quiz["pool"]))
        self.assertGreaterEqual(len(set(colors.values())), 40)  # not all the same tan
        style = json.loads(q.STYLE.read_text(encoding="utf-8"))
        p = q.build_prompt("Labrador Retriever", "Short, dense coat; black, yellow or liver", style, style["chosen"],
                           "solid black")
        self.assertIn("Coat colour: solid black", p)
        self.assertNotIn("yellow or liver", p)  # the colour list can't contradict the chosen colour

    def test_coat_hint_is_short(self):
        long = "Double coat; " + "very dense and harsh outer coat with a soft undercoat, " * 6
        self.assertLessEqual(len(q.coat_hint(long)), 160)
        self.assertEqual(q.coat_hint("Short coat."), "Short coat")


if __name__ == "__main__":
    unittest.main()
