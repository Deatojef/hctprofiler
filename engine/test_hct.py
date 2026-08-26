#!/usr/bin/env python3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from geometry import CHT_FIDUCIALS, apply_homography, corners_to_homography, patch_rect_cht
from hct_parser import parse_hct_file
from icc_eval import parse_xicclu_lab, summarize_delta_e
from color import delta_e76


class ParserTests(unittest.TestCase):
    def test_4596(self):
        ref = parse_hct_file(str(ROOT.parent / "samples" / "4596.txt"))
        self.assertEqual(ref.serial, "4596")
        self.assertEqual(ref.media_manufacturer, "FUJI")
        self.assertEqual(ref.media_code, "RVP")
        self.assertEqual(ref.media_type, "TRANSMISSION")
        self.assertEqual(len(ref.patches), 528)
        self.assertIn("A01", ref.patch_map)
        self.assertIn("B07", ref.patch_map)
        a01 = ref.patch_map["A01"]
        self.assertGreater(a01.xyz[1], 70)
        self.assertAlmostEqual(a01.lab[0], 89.127, places=2)


class GeometryTests(unittest.TestCase):
    def test_identity_homography(self):
        corners = [(float(x), float(y)) for x, y in CHT_FIDUCIALS]
        h = corners_to_homography(corners)
        origin, size = patch_rect_cht("A", 1)
        mapped = apply_homography(h, origin.reshape(1, 2))[0]
        self.assertAlmostEqual(mapped[0], origin[0], places=4)
        self.assertAlmostEqual(mapped[1], origin[1], places=4)


class ColorTests(unittest.TestCase):
    def test_delta_e76_zero(self):
        self.assertEqual(delta_e76((50, 0, 0), (50, 0, 0)), 0)

    def test_parse_xicclu_lab(self):
        stdout = """
50.000000 40.000000 30.000000 [RGB] -> 54.120 -3.210 18.400 [Lab]
10.000000 20.000000 30.000000 [RGB] -> 22.500 8.000 -12.250 [Lab]
"""
        labs = parse_xicclu_lab(stdout)
        self.assertEqual(len(labs), 2)
        self.assertAlmostEqual(labs[0][0], 54.12)
        self.assertAlmostEqual(labs[1][2], -12.25)

    def test_summarize_delta_e(self):
        stats = summarize_delta_e([((50, 0, 0), (50, 3, 4))])
        self.assertEqual(stats["patchCount"], 1)
        self.assertAlmostEqual(stats["peakDeltaE"], 5.0, places=4)
        self.assertAlmostEqual(stats["avgDeltaE"], 5.0, places=4)


if __name__ == "__main__":
    unittest.main()
