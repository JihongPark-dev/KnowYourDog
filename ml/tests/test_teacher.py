"""Run: ml/.venv/bin/python -m unittest discover -s ml/tests  (pure helpers only; PyTorch isn't needed)"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kyd_ml import teacher  # noqa: E402


class TeacherHelpersTest(unittest.TestCase):
    def test_chunks_cover_everything_once(self):
        r = teacher.chunk_ranges(5000, 2048)
        self.assertEqual(r, [(0, 2048), (2048, 4096), (4096, 5000)])
        self.assertEqual(teacher.chunk_ranges(0, 10), [])

    def test_rare_classes_weigh_more_and_mean_is_one(self):
        w = teacher.class_weights([0] * 400 + [1] * 25 + [2] * 100, 4)
        self.assertGreater(w[1], w[2])
        self.assertGreater(w[2], w[0])
        self.assertEqual(w[3], 0.0)  # class without training photos
        self.assertAlmostEqual(float(w[:3].mean()), 1.0, places=5)

    def test_group_accuracy_splits_limited_breeds(self):
        classes = ["lab", "coton"]
        y = np.array([0, 0, 1, 1])
        pred = np.array([0, 0, 1, 0])
        g = teacher.group_accuracy(pred, y, classes, limited={"coton"})
        self.assertEqual(g["all"], (0.75, 4))
        self.assertEqual(g["well-covered"], (1.0, 2))
        self.assertEqual(g["limited"], (0.5, 2))


if __name__ == "__main__":
    unittest.main()
