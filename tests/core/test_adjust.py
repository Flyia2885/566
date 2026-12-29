"""调色模块测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageEnhance

from glowline.core.models import ImageItem, ModuleContext
from glowline.core.modules import adjust


def _item(image: Image.Image, item_id: str = "img-1") -> ImageItem:
    return ImageItem(
        item_id=item_id,
        image=image,
        source_path=Path("samples") / f"{item_id}.png",
        origin_stem=item_id,
        seq=1,
    )


def _pattern_image() -> Image.Image:
    image = Image.new("RGB", (12, 8))
    for x in range(12):
        for y in range(8):
            image.putpixel((x, y), (20 * x, 15 * y, 80))
    return image


def test_adjust_order_matches_brightness_contrast_saturation() -> None:
    image = _pattern_image()
    params = {"brightness": 1.2, "contrast": 1.1, "saturation": 0.8}
    result = adjust.run([_item(image)], params, ModuleContext())
    out = result[0].image

    expected = ImageEnhance.Brightness(image).enhance(1.2)
    expected = ImageEnhance.Contrast(expected).enhance(1.1)
    expected = ImageEnhance.Color(expected).enhance(0.8)

    assert out.mode == "RGB"
    assert out.size == image.size
    assert out.tobytes() == expected.tobytes()
    assert params == {"brightness": 1.2, "contrast": 1.1, "saturation": 0.8}
    assert image.tobytes() == _pattern_image().tobytes()


def test_adjust_defaults_keep_image_unchanged() -> None:
    image = _pattern_image()
    item = _item(image)
    result = adjust.run([item], {}, ModuleContext())

    assert result[0] is not item
    assert result[0].image.tobytes() == image.tobytes()
    assert result[0].item_id == item.item_id
    assert result[0].seq == item.seq


def test_adjust_saturation_zero_makes_gray() -> None:
    image = Image.new("RGB", (4, 4), (240, 30, 60))
    result = adjust.run(
        [_item(image)],
        {"brightness": 1.0, "contrast": 1.0, "saturation": 0.0},
        ModuleContext(),
    )
    pixel = result[0].image.getpixel((0, 0))
    assert pixel[0] == pixel[1] == pixel[2]


def test_adjust_rgba_keeps_alpha_unchanged() -> None:
    image = Image.new("RGBA", (6, 4), (120, 80, 40, 123))
    image.putpixel((0, 0), (10, 20, 30, 0))
    image.putpixel((5, 3), (230, 210, 190, 255))
    alpha_before = image.getchannel("A").tobytes()

    result = adjust.run(
        [_item(image)],
        {"brightness": 1.4, "contrast": 1.2, "saturation": 0.5},
        ModuleContext(),
    )
    out = result[0].image

    assert out.mode == "RGBA"
    assert out.size == image.size
    assert out.getchannel("A").tobytes() == alpha_before
    assert out.tobytes() != image.tobytes()
    assert image.getpixel((0, 0)) == (10, 20, 30, 0)


def test_adjust_la_keeps_alpha_unchanged() -> None:
    image = Image.new("LA", (3, 3), (100, 77))
    image.putpixel((1, 1), (180, 12))
    alpha_before = image.getchannel("A").tobytes()

    result = adjust.run(
        [_item(image)],
        {"brightness": 1.5, "contrast": 1.0, "saturation": 1.0},
        ModuleContext(),
    )
    out = result[0].image

    assert out.mode == "LA"
    assert out.getchannel("A").tobytes() == alpha_before


def test_adjust_per_image_override_via_context() -> None:
    dark = Image.new("RGB", (4, 4), (50, 50, 50))
    first = _item(dark, "first")
    second = _item(dark.copy(), "second")

    overrides = {"first": {"brightness": 1.5}}
    ctx = ModuleContext(params_for=lambda item_id: overrides.get(item_id, {}))
    result = adjust.run([first, second], {"brightness": 1.0}, ctx)

    first_pixel = result[0].image.getpixel((0, 0))
    second_pixel = result[1].image.getpixel((0, 0))
    assert first_pixel[0] > 50
    assert second_pixel == (50, 50, 50)


@pytest.mark.parametrize(
    "params",
    [
        {"brightness": 2.1},
        {"brightness": -0.1},
        {"brightness": True},
        {"contrast": "1.2"},
        {"saturation": None},
    ],
)
def test_adjust_rejects_invalid_params(params: dict) -> None:
    with pytest.raises(ValueError):
        adjust.run([_item(_pattern_image())], params, ModuleContext())
