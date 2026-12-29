from __future__ import annotations

import inspect
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from PIL import Image, ImageChops

from watermarker.core.adjust import ColorAdjustments, adjustments_from_dict, apply_adjustments
from watermarker.core.batch import process_batch
from watermarker.core.collage import CollageParams, create_collage
from watermarker.core.crop import CropSpec, apply_crop
from watermarker.core.image_io import open_image


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.files = []
        for index, size in enumerate(((800, 600), (600, 800))):
            path = self.root / f"input{index}.png"
            Image.new("RGB", size, (80 + index * 40, 100, 120)).save(path)
            self.files.append(path)

    def tearDown(self):
        self.temp.cleanup()

    def test_original_positional_api_order_is_preserved(self):
        expected = [
            "files", "output_dir", "text_wm", "image_wm", "crop_ratio", "tiled",
            "output_suffix", "quality", "output_format", "keep_exif", "info_bar_style",
            "per_image_params", "progress", "should_cancel",
        ]
        parameters = list(inspect.signature(process_batch).parameters)
        self.assertEqual(parameters[:len(expected)], expected)
        self.assertEqual(parameters[-2:], ["adjustments", "collage"])

    def test_batch_crop_then_export_jpg(self):
        output = self.root / "out"
        result = process_batch(
            self.files,
            output,
            crop_ratio=(1, 1),
            adjustments=ColorAdjustments(brightness=1.1, contrast=1.1, saturation=0.9),
            output_format="jpg",
        )
        self.assertEqual(result.fail_count, 0, result.failed)
        self.assertEqual(result.ok_count, 2)
        for path in result.succeeded:
            self.assertEqual(path.suffix, ".jpg")
            with Image.open(path) as image:
                self.assertEqual(image.size, (600, 600))
                self.assertEqual(image.format, "JPEG")

    def test_collage_exports_one_png(self):
        result = process_batch(
            self.files,
            self.root / "collage",
            crop_ratio=(1, 1),
            collage=CollageParams(enabled=True, layout="horizontal"),
            output_format="png",
        )
        self.assertEqual(result.fail_count, 0, result.failed)
        self.assertEqual(result.ok_count, 1)
        self.assertEqual(result.succeeded[0].suffix, ".png")
        with Image.open(result.succeeded[0]) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (2060, 1040))

    def test_collage_keeps_source_adjustments_and_applies_overall_once(self):
        per_image = {
            str(self.files[0]): {
                "crop": "1:1", "brightness": 120, "contrast": 110, "saturation": 90,
            },
            str(self.files[1]): {
                "crop": "不裁剪", "brightness": 80, "contrast": 100, "saturation": 110,
            },
        }
        overall = ColorAdjustments(brightness=1.1, contrast=0.95, saturation=1.05)
        result = process_batch(
            self.files,
            self.root / "separate-adjustments",
            collage=CollageParams(enabled=True, layout="horizontal"),
            per_image_params=per_image,
            adjustments=overall,
            output_format="png",
        )
        self.assertEqual(result.fail_count, 0, result.failed)
        sources = []
        for path in self.files:
            data = per_image[str(path)]
            source = apply_adjustments(open_image(path), adjustments_from_dict(data))
            sources.append(apply_crop(source, CropSpec(ratio=(1, 1) if data["crop"] == "1:1" else None)))
        expected = create_collage(
            sources, CollageParams(enabled=True, layout="horizontal"), cell_size=(1000, 1000)
        )
        expected = apply_adjustments(expected, overall)
        with Image.open(result.succeeded[0]) as actual:
            difference = ImageChops.difference(actual.convert("RGBA"), expected.convert("RGBA"))
            self.assertIsNone(difference.getbbox())

    def test_collage_selected_subset_does_not_include_other_files(self):
        third = self.root / "not-selected.png"
        Image.new("RGB", (300, 300), (240, 20, 20)).save(third)
        selected = [self.files[1], third]
        per_image = {
            str(path): {"crop": "不裁剪", "brightness": 100, "contrast": 100, "saturation": 100}
            for path in selected
        }
        result = process_batch(
            selected,
            self.root / "selected-subset",
            collage=CollageParams(enabled=True, layout="horizontal"),
            per_image_params=per_image,
            output_format="png",
        )
        self.assertEqual(result.fail_count, 0, result.failed)
        sources = [open_image(path) for path in selected]
        expected = create_collage(
            sources, CollageParams(enabled=True, layout="horizontal"), cell_size=(1000, 1000)
        )
        with Image.open(result.succeeded[0]) as actual:
            difference = ImageChops.difference(actual.convert("RGBA"), expected.convert("RGBA"))
            self.assertIsNone(difference.getbbox())

    def test_collage_requires_two_images(self):
        result = process_batch(
            self.files[:1],
            self.root / "invalid",
            collage=CollageParams(enabled=True),
            output_format="jpg",
        )
        self.assertEqual(result.fail_count, 1)


if __name__ == "__main__":
    unittest.main()
