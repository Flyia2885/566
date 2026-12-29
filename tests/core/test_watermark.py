"""水印合成模块测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageChops

from glowline.core.constants import WATERMARK_FONT_FILENAME
from glowline.core.models import ImageItem, ModuleContext
from glowline.core.modules import watermark


def _item(image: Image.Image, item_id: str = "img-1") -> ImageItem:
    return ImageItem(
        item_id=item_id,
        image=image,
        source_path=Path("samples") / f"{item_id}.png",
        origin_stem=item_id,
        seq=1,
    )


def _diff_bbox(before: Image.Image, after: Image.Image) -> tuple[int, int, int, int] | None:
    diff = ImageChops.difference(before.convert("RGB"), after.convert("RGB"))
    return diff.getbbox()


def test_bundled_font_exists() -> None:
    font_path = (
        Path(__file__).resolve().parents[2]
        / "glowline"
        / "assets"
        / "fonts"
        / WATERMARK_FONT_FILENAME
    )
    assert font_path.is_file()
    assert font_path.stat().st_size > 0


def test_text_watermark_renders_chinese_and_keeps_metadata() -> None:
    base = Image.new("RGB", (320, 200), (10, 20, 30))
    item = _item(base)
    params = {
        "type": "text",
        "text": "光影 Watermark",
        "size_ratio": 0.2,
        "color": [255, 0, 0],
        "opacity": 1.0,
        "rx": 0.5,
        "ry": 0.5,
    }
    result = watermark.run([item], params, ModuleContext())
    out = result[0].image

    assert result[0] is not item
    assert result[0].item_id == "img-1"
    assert result[0].origin_stem == "img-1"
    assert out.mode == "RGB"
    assert out.size == base.size
    assert base.tobytes() == Image.new("RGB", (320, 200), (10, 20, 30)).tobytes()
    assert params["text"] == "光影 Watermark"

    bbox = _diff_bbox(base, out)
    assert bbox is not None
    raw = out.tobytes()
    red_pixels = sum(
        1
        for index in range(0, len(raw), 3)
        if raw[index] > 150 and raw[index + 1] < 80 and raw[index + 2] < 80
    )
    assert red_pixels > 50


def test_text_watermark_rgba_preserves_alpha_outside() -> None:
    base = Image.new("RGBA", (240, 160), (20, 20, 20, 128))
    result = watermark.run(
        [_item(base)],
        {
            "type": "text",
            "text": "水印",
            "size_ratio": 0.2,
            "color": [255, 255, 255],
            "opacity": 0.8,
            "rx": 0.5,
            "ry": 0.5,
        },
        ModuleContext(),
    )
    out = result[0].image

    assert out.mode == "RGBA"
    assert out.size == base.size
    assert out.getpixel((0, 0)) == (20, 20, 20, 128)
    assert out.getchannel("A").tobytes() != base.getchannel("A").tobytes()
    assert base.getpixel((0, 0)) == (20, 20, 20, 128)


def test_watermark_per_image_override_changes_position() -> None:
    base = Image.new("RGB", (300, 120), (0, 0, 0))
    left_item = _item(base.copy(), "left")
    right_item = _item(base.copy(), "right")

    def params_for(item_id: str) -> dict:
        return {
            "type": "text",
            "text": "水印",
            "size_ratio": 0.2,
            "color": [255, 255, 255],
            "opacity": 1.0,
            "rx": 0.2 if item_id == "left" else 0.8,
            "ry": 0.5,
        }

    ctx = ModuleContext(params_for=params_for)
    result = watermark.run(
        [left_item, right_item],
        {"type": "text", "text": "水印", "rx": 0.5, "ry": 0.5},
        ctx,
    )

    left_bbox = _diff_bbox(base, result[0].image)
    right_bbox = _diff_bbox(base, result[1].image)
    assert left_bbox is not None and right_bbox is not None
    assert (left_bbox[0] + left_bbox[2]) / 2 < 100
    assert (right_bbox[0] + right_bbox[2]) / 2 > 200


def test_watermark_empty_text_or_zero_opacity_is_noop() -> None:
    base = Image.new("RGB", (120, 80), (1, 2, 3))
    cases = [
        {"type": "text", "text": "", "opacity": 1.0},
        {"type": "text", "text": "水印", "opacity": 0.0},
    ]
    for params in cases:
        out = watermark.run([_item(base)], params, ModuleContext())[0].image
        assert out.mode == base.mode
        assert out.tobytes() == base.tobytes()


def test_image_watermark_position_scale_and_opacity(tmp_path: Path) -> None:
    wm_path = tmp_path / "红色水印.png"
    Image.new("RGBA", (40, 20), (255, 0, 0, 255)).save(wm_path)

    base = Image.new("RGB", (200, 100), (0, 0, 255))
    out = watermark.run(
        [_item(base)],
        {
            "type": "image",
            "image_path": str(wm_path),
            "size_ratio": 0.4,
            "opacity": 0.5,
            "rx": 0.5,
            "ry": 0.5,
        },
        ModuleContext(),
    )[0].image

    # target_h=40, target_w=80，居中 left=60, top=30
    assert out.mode == "RGB"
    assert out.size == base.size
    assert out.getpixel((0, 0)) == (0, 0, 255)
    pixel = out.getpixel((100, 50))
    assert pixel[0] > 100
    assert pixel[1] < 20
    assert 90 < pixel[2] < 170


def test_image_watermark_rgba_base_keeps_mode(tmp_path: Path) -> None:
    wm_path = tmp_path / "wm.png"
    Image.new("RGBA", (20, 20), (0, 255, 0, 255)).save(wm_path)
    base = Image.new("RGBA", (100, 100), (0, 0, 255, 200))
    out = watermark.run(
        [_item(base)],
        {
            "type": "image",
            "image_path": str(wm_path),
            "size_ratio": 0.2,
            "opacity": 1.0,
            "rx": 0.5,
            "ry": 0.5,
        },
        ModuleContext(),
    )[0].image

    assert out.mode == "RGBA"
    assert out.getpixel((0, 0)) == (0, 0, 255, 200)
    center = out.getpixel((50, 50))
    assert center[1] > 200


@pytest.mark.parametrize(
    "params",
    [
        {"type": "video"},
        {"type": "text", "text": "x", "opacity": 1.1},
        {"type": "text", "text": "x", "opacity": True},
        {"type": "text", "text": "x", "size_ratio": 0.001},
        {"type": "text", "text": "x", "color": [256, 0, 0]},
        {"type": "text", "text": "x", "color": [255, 0]},
        {"type": "text", "text": "x", "rx": -0.1},
        {"type": "text", "text": "x", "ry": 1.1},
        {"type": "text", "text": 123},
        {"type": "image", "image_path": None},
        {"type": "image", "image_path": ""},
    ],
)
def test_watermark_rejects_invalid_params(params: dict) -> None:
    with pytest.raises(ValueError):
        watermark.run([_item(Image.new("RGB", (100, 80)))], params, ModuleContext())


def test_image_watermark_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        watermark.run(
            [_item(Image.new("RGB", (100, 80)))],
            {"type": "image", "image_path": str(tmp_path / "missing.png")},
            ModuleContext(),
        )
