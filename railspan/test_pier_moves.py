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

    def test_combined_layouts(self):
        options = search(layout=True)
        self.assertEqual(len(options), 3)
        self.assertEqual(options[0]["stations"], (0, 43, 86, 110))
        self.assertEqual(options[-1]["movement"], 12)
        for option in options:
            self.assertEqual(option["remaining"], 0)
            self.assertEqual(option["stations"][::3], (0, 110))
            self.assertTrue(all(abs(x-y) <= 15 for x, y in zip(option["stations"], [0,30,80,110])))

    def test_layout_without_obstacles(self):
        project = dict(EXAMPLE, start=100, obstacles=[], spans=[20, 50, 20])
        options = search(project=project, layout=True, minimum=30, maximum=30)
        self.assertEqual(options[0]["stations"], (100, 130, 160, 190))
        self.assertEqual(options[0]["spread"], 0)
        self.assertEqual(search(project=project, layout=True, maximum=29), [])
        self.assertEqual(search(project=dict(project, spans=[30]*3), layout=True), [])
        with self.assertRaises(ValueError):
            search(project=dict(project, spans=[30]), layout=True)

    def test_curved_layout_recheck(self):
        for kind in TYPES:
            project = dict(EXAMPLE, kind=kind, width=24, curve_radius=-700, cant_mm=100)
            options = search(project=project, layout=True, step=2, maximum=50)
            self.assertTrue(options, kind)
            for option in options:
                trial = dict(project, spans=[], support_stations=list(option["stations"]))
                self.assertEqual(len(generate(trial)["findings"]), option["remaining"])
                self.assertLessEqual(max(option["spans"]), 50)

    def test_cable_gauge_conflicts_excluded(self):
        project = dict(EXAMPLE, kind="cable", curve_radius=-700, cant_mm=100)
        self.assertEqual(search(project=project, layout=True, step=2, maximum=50), [])

    def test_variable_count_recheck(self):
        for kind in TYPES:
            project = dict(EXAMPLE, kind=kind, obstacles=[], start=125.625, width=24)
            options = search(project=project, vary_count=True, minimum=20, maximum=60,
                             min_count=2, max_count=5)
            self.assertTrue(options, kind)
            for option in options:
                path = option["stations"]
                self.assertEqual((path[0], path[-1]), (125.625, 235.625))
                self.assertNotEqual(option["count"], 3)
                self.assertEqual(len(path), option["count"]+1)
                self.assertTrue(all(20 <= s <= 60 for s in option["spans"]))
                trial = dict(project, spans=[], support_stations=list(path))
                self.assertEqual(len(generate(trial)["findings"]), option["remaining"])

    def test_count_selection(self):
        options = search(vary_count=True, min_count=1, max_count=5)
        self.assertEqual([o["count"] for o in options], [1, 2, 4])
        self.assertTrue(all(o["remaining"] == 0 for o in options))
        self.assertEqual(search(vary_count=True, min_count=3, max_count=3), [])
        self.assertEqual(search(vary_count=True, minimum=60, maximum=100), [])
        with self.assertRaises(ValueError):
            search(vary_count=True, min_count=4, max_count=2)

    def test_single_span_to_multiple(self):
        project = dict(EXAMPLE, obstacles=[], spans=[], support_stations=[10, 120])
        options = search(project=project, vary_count=True, minimum=55, maximum=55)
        self.assertEqual(options[0]["stations"], (10, 65, 120))

    def test_pier_dimensions_and_probe_consistency(self):
        project = dict(EXAMPLE, pier_length=8, pier_width=6)
        model = generate(project)
        bodies = [o for o in model["objects"] if o["name"] in ("교대 A1", "교각 P1")]
        self.assertEqual([o["max"][0]-o["min"][0] for o in bodies], [2, 8])
        self.assertEqual(bodies[1]["max"][1]-bodies[1]["min"][1], 6)
        # First and last probes represent piers even when their indices match abutments.
        probes = generate(project, support_probes=[22, 30, 80, 39])
        self.assertGreater(probes[22], 0)
        self.assertGreater(probes[39], 0)
        self.assertEqual(generate(EXAMPLE, support_probes=[22, 39]), {22: 0, 39: 0})
        for key in ("pier_length", "pier_width"):
            with self.assertRaises(ValueError):
                generate(dict(project, **{key: -1}))
