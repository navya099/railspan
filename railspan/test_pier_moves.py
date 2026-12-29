import unittest

from .engine import EXAMPLE, TYPES, generate
from .pier_moves import suggest


def search(**options):
    return suggest(dict(dict(project=EXAMPLE, minimum=5, maximum=500, limit=15, step=1, pier=1),
                        **options))


class PierTests(unittest.TestCase):
    def test_span_limits_and_step(self):
        self.assertEqual([o["station"] for o in search(maximum=50)], [37])
        self.assertEqual(search(maximum=40)[0]["adjacent"], [40, 40])
        self.assertEqual(search(maximum=39), [])
        self.assertEqual(search(limit=5), [])
        self.assertEqual([o["station"] for o in search(step=2)], [24, 38])
        self.assertEqual(EXAMPLE["spans"], [30, 50, 30])

    def test_sequential_moves(self):
        project = dict(EXAMPLE, spans=[], support_stations=[0, 24, 80, 110])
        option, = search(project=project, pier=2)
        self.assertEqual(option["station"], 86)
        self.assertEqual(option["remaining"], 0)
        self.assertEqual(search(project=project, pier=2, maximum=60), [])
        with self.assertRaises(ValueError):
            search(project=project, pier=1)

    def test_validated_proposals(self):
        for kind in TYPES:
            project = dict(EXAMPLE, kind=kind)
            options = search(project=project)
            self.assertTrue(options)
            for option in options:
                updated = generate(dict(project, spans=[], support_stations=[0,option["station"],80,110]))
                self.assertEqual(len(updated["findings"]), option["remaining"])
                self.assertFalse(any(updated["objects"][h["part"]-1].get("support_index")==1
                                     for h in updated["findings"]))

    def test_invalid_inputs(self):
        for args in (dict(pier=0), dict(pier=3), dict(step=0), dict(minimum=50, maximum=20),
                     dict(limit=100, step=.1)):
            with self.assertRaises(ValueError):
                search(**args)
