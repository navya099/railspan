import unittest

from .engine import EXAMPLE, TYPES, generate


def section(station, **options):
    lines, _ = generate(dict(EXAMPLE, section_station=station, **options), transverse=True)
    return {layer: points for layer, points, _ in lines}


class SectionTests(unittest.TestCase):
    def test_support_and_span(self):
        for kind in TYPES:
            layers = section(30, kind=kind)
            self.assertTrue({"PIER", "FOUNDATION", "BEARING", "OBSTACLES"} <= layers.keys())
            self.assertNotIn("PIER", section(55, kind=kind))
        self.assertNotIn("OBSTACLES", section(30, site_x=500000, site_y=300000))
        with self.assertRaises(ValueError):
            section(111)

    def test_cant_and_elevation(self):
        for radius in (-700, 700):
            layers = section(55, curve_radius=radius, cant_mm=100, tracks=1,
                             profile=[[0, 15], [110, 17]], azimuth=37, site_x=400000)
            self.assertAlmostEqual(layers["DECK"][2][1], 16)
            for layer in ("VEHICLE", "STRUCTURE"):
                left, right, top, _ = layers[layer]
                self.assertGreater((left[1] - right[1]) * radius, 0)
                self.assertGreater((top[0] - right[0]) * radius, 0)

    def test_plane_matches_support_normal(self):
        for radius in (-700, 700):
            config = dict(EXAMPLE, section_station=30, curve_radius=radius,
                          azimuth=37, site_x=400000, site_y=300000)
            model = generate(config)
            plane = generate(config, section_preview=True)["plane"]
            self.assertEqual(plane["station"], 30)
            a, b = model["support_plan"][1]["ends"]
            left, right, upper_right, upper_left = plane["corners"]
            self.assertEqual(left[:2], upper_left[:2])
            self.assertEqual(right[:2], upper_right[:2])
            self.assertLess(left[2], 0)
            self.assertGreater(upper_left[2], 15)
            for i in (0, 1):
                self.assertAlmostEqual(left[i]+right[i], a[i]+b[i])
                self.assertAlmostEqual(left[i]-right[i], (b[i]-a[i])*17/11)

    def test_section_identifies_finding_objects(self):
        model = generate(EXAMPLE)
        for hit in model["findings"] + model["vertical_clearances"]:
            preview = generate(dict(EXAMPLE, section_station=hit["station"]), section_preview=True)
            ids = preview["object_ids"]
            self.assertEqual(len(ids), len(preview["lines"]))
            self.assertTrue({hit["part"], hit["target"]} <= set().union(*ids))

    def test_shared_contour_tracks_both_spans(self):
        preview = generate(dict(EXAMPLE, section_station=30), section_preview=True)
        girders = [ids for line, ids in zip(preview["lines"], preview["object_ids"])
                   if line[0] == "GIRDER"]
        self.assertEqual([len(ids) for ids in girders], [2]*4)
