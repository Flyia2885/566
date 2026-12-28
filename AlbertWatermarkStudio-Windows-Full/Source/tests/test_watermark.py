"""水印核心测试，字体使用项目资源，Windows / macOS / Linux 均可运行。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from PIL import Image, ImageChops

from watermarker.core.watermark import (
    ImageWatermark,
    TextWatermark,
    add_image_watermark,
    add_text_watermark,
)
from watermarker.resources import resource_path

FONT = str(resource_path("assets", "fonts", "MiSans-Regular.ttf"))


def make_img(w=800, h=600, color=(120, 140, 180)):
    return Image.new("RGB", (w, h), color)


class WatermarkTests(unittest.TestCase):
    def test_text_watermark_preserves_size(self):
        img = make_img()
        out = add_text_watermark(img, TextWatermark(text="测试", font_path=FONT))
        self.assertEqual(out.size, img.size)

    def test_text_watermark_changes_pixels(self):
        img = make_img(color=(0, 0, 0))
        out = add_text_watermark(
            img,
            TextWatermark(text="© TEST", font_path=FONT, position="右下"),
        )
        region = out.crop((out.width - 200, out.height - 100, out.width, out.height))
        self.assertTrue(any(sum(p[:3]) > 200 for p in region.get_flattened_data()))

    def test_image_watermark_preserves_size(self):
        img = make_img()
        logo = Image.new("RGBA", (100, 50), (255, 0, 0, 255))
        out = add_image_watermark(img, ImageWatermark(scale=0.2), wm_img=logo)
        self.assertEqual(out.size, img.size)

    def test_image_watermark_scales_down(self):
        img = make_img(w=1000, h=800)
        logo = Image.new("RGBA", (2000, 1000), (255, 0, 0, 255))
        out = add_image_watermark(img, ImageWatermark(scale=0.2), wm_img=logo)
        self.assertEqual(out.size, img.size)

    def test_free_position_changes_rendered_location(self):
        img = make_img(color=(0, 0, 0))
        left = add_text_watermark(
            img,
            TextWatermark(text="TEST", font_path=FONT, free_position=(0.25, 0.5)),
        )
        right = add_text_watermark(
            img,
            TextWatermark(text="TEST", font_path=FONT, free_position=(0.75, 0.5)),
        )
        self.assertIsNotNone(ImageChops.difference(left.convert("RGB"), right.convert("RGB")).getbbox())


if __name__ == "__main__":
    unittest.main()
