import unittest

from .engine import EXAMPLE, generate
from .longitudinal import crossings


class ProfileTests(unittest.TestCase):
    def test_multiple_crossings(self):
        axis = [(0, (0, 0)), (5, (5, 0)), (10, (10, 0)), (20, (0, 0))]
        self.assertEqual(crossings(axis, (2, -1), (8, 1)), [[2, 8], [12, 18]])
        self.assertEqual(crossings(axis, (2, 1), (8, 2)), [])

    def test_curved_bridge(self):
        config = dict(EXAMPLE, start=100, curve_radius=-700, profile=[[100, 15], [210, 26]],
                      ground_profile=[[100, 0], [135.5, 2], [210, 0]])
        lines, labels = generate(config, longitudinal=True)
        ground = next(points for layer, points, _ in lines if layer == "GROUND")
        deck = next(points for layer, points, _ in lines if layer == "DECK")
        self.assertIn((135.5, 2), ground)
        self.assertIn((130, 18), deck)
        self.assertEqual(labels[1][2], "P1 STA 130.000 EL 18.000")
