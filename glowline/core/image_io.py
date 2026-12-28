"""图片读取与 EXIF 方向校正（成员 A 负责，Day 1 实现）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .constants import SUPPORTED_FORMATS


def load_image(path: str | Path) -> Image.Image:
    """读取 JPG/JPEG/PNG 并返回已完成 EXIF 方向校正的图片。"""
    src = Path(path).expanduser()

    if not src.exists():
        raise FileNotFoundError(f"图片文件不存在：{src}")
    if not src.is_file():
        raise ValueError(f"图片路径不是文件：{src}")

    suffix = src.suffix.lower()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(
            f"不支持的图片格式：{suffix or '无扩展名'}，仅支持 JPG/JPEG/PNG"
        )

    try:
        with Image.open(src) as im:
            im.load()
            return ImageOps.exif_transpose(im)
    except UnidentifiedImageError as exc:
        raise ValueError(
            f"无法识别图片文件（可能已损坏或不是有效图片）：{src}"
        ) from exc
    except OSError as exc:
        raise OSError(f"读取图片失败：{src}：{exc}") from exc
