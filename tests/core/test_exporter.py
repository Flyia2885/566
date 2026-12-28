"""exporter 的 Day 1 测试。"""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

import pytest
from PIL import Image

from glowline.core.exporter import build_output_path, save_image


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_build_output_path_naming_and_anti_overwrite(tmp_path: Path) -> None:
    source = tmp_path / "输入" / "IMG_1234.jpg"
    output_dir = tmp_path / "输出"

    first = build_output_path(source, output_dir, 1, "JPG")
    assert first == output_dir / "IMG_1234_001.jpg"

    first.parent.mkdir(parents=True, exist_ok=True)
    first.touch()

    second = build_output_path(source, output_dir, 1, "JPG")
    assert second == output_dir / "IMG_1234_001-1.jpg"
    second.touch()

    third = build_output_path(source, output_dir, 1, "JPG")
    assert third == output_dir / "IMG_1234_001-2.jpg"

    assert build_output_path(source, output_dir, 12, "PNG") == output_dir / "IMG_1234_012.png"

    with pytest.raises(ValueError, match="正整数"):
        build_output_path(source, output_dir, 0, "JPG")
    with pytest.raises(ValueError, match="不支持的导出格式"):
        build_output_path(source, output_dir, 1, "GIF")


def test_save_image_jpg_and_png_mode_rules(tmp_path: Path) -> None:
    rgba = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    for x in range(16, 32):
        for y in range(32):
            rgba.putpixel((x, y), (255, 0, 0, 255))
    rgba.putpixel((20, 20), (0, 0, 255, 128))

    jpg_path = tmp_path / "输出" / "透明转白.jpg"
    result = save_image(rgba, jpg_path, "JPG", quality=95, background=(255, 255, 255))
    assert result == jpg_path
    with Image.open(jpg_path) as jpg:
        assert jpg.format == "JPEG"
        assert jpg.mode == "RGB"
        assert jpg.size == (32, 32)
        white_pixel = jpg.getpixel((4, 16))
        assert all(channel > 240 for channel in white_pixel)
        red_pixel = jpg.getpixel((28, 16))
        assert red_pixel[0] > 200 and red_pixel[1] < 80 and red_pixel[2] < 80

    png_path = tmp_path / "输出" / "保留透明.png"
    save_image(rgba, png_path, "PNG", compress_level=9)
    with Image.open(png_path) as png:
        assert png.format == "PNG"
        assert png.mode == "RGBA"
        assert png.getpixel((4, 16))[3] == 0
        assert png.getpixel((20, 20))[3] == 128


def test_jpg_quality_changes_file_size(tmp_path: Path) -> None:
    rng = random.Random(42)
    raw = bytes(rng.randrange(256) for _ in range(96 * 96 * 3))
    img = Image.frombytes("RGB", (96, 96), raw)

    high = tmp_path / "high.jpg"
    low = tmp_path / "low.jpg"
    save_image(img, high, "JPG", quality=95)
    save_image(img, low, "JPG", quality=40)

    assert high.stat().st_size > low.stat().st_size


def test_png_compress_level_is_lossless(tmp_path: Path) -> None:
    img = Image.new("RGB", (64, 64), (12, 34, 56))
    for i in range(64):
        img.putpixel((i, i), (255, 255, 255))

    level0 = tmp_path / "level0.png"
    level9 = tmp_path / "level9.png"
    save_image(img, level0, "PNG", compress_level=0)
    save_image(img, level9, "PNG", compress_level=9)

    with Image.open(level0) as a, Image.open(level9) as b:
        assert a.tobytes() == b.tobytes()
    assert level0.stat().st_size > level9.stat().st_size


def test_save_image_strips_exif(tmp_path: Path) -> None:
    src = tmp_path / "with_exif.jpg"
    original = Image.new("RGB", (40, 20), (255, 0, 0))
    exif = Image.Exif()
    exif[0x0112] = 6
    exif[0x0131] = "pytest"
    original.save(src, format="JPEG", exif=exif)

    with Image.open(src) as loaded:
        assert loaded.getexif().get(0x0112) == 6
        output = tmp_path / "without_exif.jpg"
        save_image(loaded, output, "JPG")

    with Image.open(output) as saved:
        assert saved.getexif().get(0x0112) is None
        assert saved.getexif().get(0x0131) is None


def test_export_does_not_modify_original(tmp_path: Path) -> None:
    source = tmp_path / "source" / "photo.jpg"
    source.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (20, 20), (100, 150, 200)).save(source, format="JPEG")
    before = _sha256(source)

    output_dir = source.parent / "output"
    with Image.open(source) as loaded:
        loaded.load()
        target = build_output_path(source, output_dir, 1, "JPG")
        save_image(loaded, target, "JPG")

    assert target.exists()
    assert target.parent == output_dir
    assert _sha256(source) == before


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"fmt": "GIF"}, "不支持的导出格式"),
        ({"fmt": "JPG", "quality": 0}, "质量"),
        ({"fmt": "JPG", "quality": 101}, "质量"),
        ({"fmt": "PNG", "compress_level": -1}, "压缩级别"),
        ({"fmt": "PNG", "compress_level": 10}, "压缩级别"),
        ({"fmt": "JPG", "background": (0, 0)}, "背景色"),
        ({"fmt": "JPG", "background": (0, 0, 300)}, "背景色"),
    ],
)
def test_save_image_rejects_invalid_params(
    tmp_path: Path, kwargs: dict, message: str
) -> None:
    img = Image.new("RGB", (8, 8), (0, 0, 0))
    fmt = kwargs["fmt"]
    options = {key: value for key, value in kwargs.items() if key != "fmt"}
    target = tmp_path / "invalid.out"

    with pytest.raises(ValueError, match=message):
        save_image(img, target, fmt, **options)
    assert not target.exists()


def test_save_failure_cleans_partial_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    img = Image.new("RGB", (8, 8), (0, 0, 0))
    target = tmp_path / "broken.jpg"

    def fake_save(self: Image.Image, fp: object, *args: object, **kwargs: object) -> None:
        Path(fp).write_bytes(b"partial")  # type: ignore[arg-type]
        raise OSError("模拟磁盘写入失败")

    monkeypatch.setattr(Image.Image, "save", fake_save)

    with pytest.raises(OSError, match="模拟磁盘写入失败"):
        save_image(img, target, "JPG")
    assert not target.exists()
