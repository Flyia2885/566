"""按比例居中裁剪模块测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from glowline.core.models import ImageItem, ModuleContext
from glowline.core.modules import crop


def _item(image: Image.Image, item_id: str = "img-1") -> ImageItem:
    return ImageItem(
        item_id=item_id,
        image=image,
        source_path=Path("samples") / f"{item_id}.png",
        origin_stem=item_id,
        seq=1,
    )


def test_crop_original_keeps_size() -> None:
    image = Image.new("RGB", (100, 60), (10, 20, 30))
    result = crop.run([_item(image)], {"ratio": "original"}, ModuleContext())
    assert result[0].image.size == (100, 60)
    assert result[0].image.tobytes() == image.tobytes()


def test_crop_1_to_1_centers_and_keeps_content() -> None:
    image = Image.new("RGB", (100, 60), (0, 0, 0))
    image.putpixel((20, 0), (255, 0, 0))
    result = crop.run([_item(image)], {"ratio": "1:1"}, ModuleContext())
    out = result[0].image

    # W/H > 1/1：裁剪高度 60，宽度 floor(60*1/1)=60，left=(100-60)//2=20
    assert out.size == (60, 60)
    assert out.getpixel((0, 0)) == (255, 0, 0)


def test_crop_16_to_9_on_square_image() -> None:
    image = Image.new("RGB", (100, 100), (0, 0, 0))
    image.putpixel((0, 22), (0, 255, 0))
    image.putpixel((0, 21), (255, 0, 0))
    result = crop.run([_item(image)], {"ratio": "16:9"}, ModuleContext())
    out = result[0].image

    # 高度 floor(100*9/16)=56，top=(100-56)//2=22
    assert out.size == (100, 56)
    assert out.getpixel((0, 0)) == (0, 255, 0)


def test_crop_9_to_16_on_tall_image() -> None:
    image = Image.new("RGB", (100, 200), (5, 6, 7))
    result = crop.run([_item(image)], {"ratio": "9:16"}, ModuleContext())
    out = result[0].image

    # W/H = 0.5 <= 9/16：裁剪宽度 100，高度 floor(100*16/9)=177
    assert out.size == (100, 177)
    assert out.mode == "RGB"


def test_crop_tiny_image_min_one_pixel() -> None:
    image = Image.new("RGB", (1, 1), (9, 9, 9))
    result = crop.run([_item(image)], {"ratio": "16:9"}, ModuleContext())
    assert result[0].image.size == (1, 1)


def test_crop_rgba_keeps_alpha() -> None:
    image = Image.new("RGBA", (40, 20), (255, 0, 0, 100))
    result = crop.run([_item(image)], {"ratio": "1:1"}, ModuleContext())
    out = result[0].image
    assert out.mode == "RGBA"
    assert out.size == (20, 20)
    assert out.getpixel((0, 0)) == (255, 0, 0, 100)


def test_crop_per_image_override_via_context() -> None:
    first = _item(Image.new("RGB", (100, 60)), "first")
    second = _item(Image.new("RGB", (80, 40)), "second")
    overrides = {"first": {"ratio": "1:1"}, "second": {"ratio": "original"}}
    ctx = ModuleContext(params_for=lambda item_id: overrides.get(item_id, {}))
    result = crop.run([first, second], {"ratio": "original"}, ctx)

    assert result[0].image.size == (60, 60)
    assert result[1].image.size == (80, 40)


@pytest.mark.parametrize("ratio", ["2:1", "1:1 ", "", None, 1])
def test_crop_rejects_invalid_ratio(ratio: object) -> None:
    with pytest.raises(ValueError):
        crop.run(
            [_item(Image.new("RGB", (40, 30)))],
            {"ratio": ratio},
            ModuleContext(),
        )
