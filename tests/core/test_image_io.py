"""load_image 的 Day 1 测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from glowline.core.image_io import load_image


def _make_left_red_right_blue(size: tuple[int, int] = (40, 20)) -> Image.Image:
    """生成左半红、右半蓝的非对称测试图，便于验证旋转方向。"""
    width, height = size
    img = Image.new("RGB", size)
    for x in range(width):
        color = (255, 0, 0) if x < width // 2 else (0, 0, 255)
        for y in range(height):
            img.putpixel((x, y), color)
    return img


def _assert_red_dominant(pixel: tuple[int, ...]) -> None:
    r, g, b = pixel[:3]
    assert r > 180 and g < 90 and b < 90


def _assert_blue_dominant(pixel: tuple[int, ...]) -> None:
    r, g, b = pixel[:3]
    assert b > 180 and r < 90 and g < 90


@pytest.mark.parametrize(
    ("suffix", "fmt"),
    [(".jpg", "JPEG"), (".JPG", "JPEG"), (".png", "PNG")],
)
def test_load_jpg_and_png_from_chinese_path(tmp_path: Path, suffix: str, fmt: str) -> None:
    src = tmp_path / "中文目录" / f"测试图片{suffix}"
    src.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "PNG":
        original = Image.new("RGBA", (3, 2), (10, 20, 30, 128))
    else:
        original = Image.new("RGB", (3, 2), (10, 20, 30))
    original.save(src, format=fmt)

    loaded = load_image(src)

    assert isinstance(loaded, Image.Image)
    assert loaded.size == (3, 2)
    if fmt == "PNG":
        assert loaded.mode == "RGBA"
        assert loaded.getpixel((1, 1)) == (10, 20, 30, 128)
    else:
        assert loaded.mode == "RGB"


@pytest.mark.parametrize(
    ("orientation", "top_is_red"),
    [(6, True), (8, False)],
)
def test_load_image_fixes_exif_orientation(
    tmp_path: Path, orientation: int, top_is_red: bool
) -> None:
    src = tmp_path / f"orientation_{orientation}.jpg"
    original = _make_left_red_right_blue((40, 20))

    exif = Image.Exif()
    exif[0x0112] = orientation
    original.save(src, format="JPEG", exif=exif, quality=100)

    loaded = load_image(src)

    assert loaded.size == (20, 40)
    top_pixel = loaded.getpixel((10, 10))
    bottom_pixel = loaded.getpixel((10, 30))
    if top_is_red:
        _assert_red_dominant(top_pixel)
        _assert_blue_dominant(bottom_pixel)
    else:
        _assert_blue_dominant(top_pixel)
        _assert_red_dominant(bottom_pixel)
    assert loaded.getexif().get(0x0112) in (None, 1)


def test_load_image_rejects_missing_and_invalid_files(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="不存在"):
        load_image(tmp_path / "missing.jpg")

    gif = tmp_path / "demo.gif"
    gif.write_bytes(b"GIF89a")
    with pytest.raises(ValueError, match="不支持"):
        load_image(gif)

    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"not an image")
    with pytest.raises(ValueError, match="无法识别"):
        load_image(broken)

    directory = tmp_path / "dir.png"
    directory.mkdir()
    with pytest.raises(ValueError, match="不是文件"):
        load_image(directory)
