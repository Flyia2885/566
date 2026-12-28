from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from PIL import Image

from watermarker.core.collage import CollageParams, collage_from_dict, create_collage


class CollageTests(unittest.TestCase):
    def setUp(self):
        self.images = [
            Image.new("RGB", (100, 50), (255, 0, 0)),
            Image.new("RGB", (50, 100), (0, 255, 0)),
        ]

    def test_horizontal_dimensions_and_background(self):
        params = CollageParams(
            enabled=True,
            layout="horizontal",
            border_width=10,
            spacing=8,
            background_color=(1, 2, 3),
        )
        result = create_collage(self.images, params, cell_size=(100, 100))
        self.assertEqual(result.size, (228, 120))
        self.assertEqual(result.getpixel((0, 0))[:3], (1, 2, 3))

    def test_vertical_dimensions(self):
        result = create_collage(
            self.images,
            CollageParams(layout="vertical", border_width=0, spacing=5),
            cell_size=(80, 60),
        )
        self.assertEqual(result.size, (80, 125))

    def test_ui_dict_conversion(self):
        params = collage_from_dict({
            "collage_enabled": True,
            "collage_layout": "网格",
            "collage_border": 12,
            "collage_background": [10, 20, 30],
            "collage_radius": 6,
            "collage_spacing": 4,
        })
        self.assertTrue(params.enabled)
        self.assertEqual(params.layout, "grid")
        self.assertEqual(params.background_color, (10, 20, 30))

    def test_empty_input_is_rejected(self):
        with self.assertRaises(ValueError):
            create_collage([], CollageParams())


if __name__ == "__main__":
    unittest.main()
