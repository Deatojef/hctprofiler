#!/usr/bin/env python3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from geometry import CHT_FIDUCIALS, apply_homography, corners_to_homography, patch_rect_cht
from hct_parser import parse_hct_file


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


if __name__ == "__main__":
    unittest.main()
