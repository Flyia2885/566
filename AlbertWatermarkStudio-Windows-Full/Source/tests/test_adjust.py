from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from PIL import Image, ImageStat

from watermarker.core.adjust import ColorAdjustments, apply_adjustments, color_matrix


class AdjustmentTests(unittest.TestCase):
    def test_identity_matrix(self):
        self.assertEqual(
            color_matrix(ColorAdjustments()),
            (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0),
        )

    def test_brightness_increases_mean(self):
        image = Image.new("RGB", (20, 20), (80, 80, 80))
        result = apply_adjustments(image, ColorAdjustments(brightness=1.5))
        self.assertGreater(ImageStat.Stat(result).mean[0], 100)

    def test_zero_saturation_produces_gray(self):
        image = Image.new("RGB", (2, 2), (200, 40, 20))
        result = apply_adjustments(image, ColorAdjustments(saturation=0))
        red, green, blue = result.getpixel((0, 0))[:3]
        self.assertLessEqual(max(red, green, blue) - min(red, green, blue), 1)

    def test_alpha_is_preserved(self):
        image = Image.new("RGBA", (2, 2), (100, 80, 60, 123))
        result = apply_adjustments(image, ColorAdjustments(contrast=1.2))
        self.assertEqual(result.getchannel("A").getpixel((0, 0)), 123)


if __name__ == "__main__":
    unittest.main()
