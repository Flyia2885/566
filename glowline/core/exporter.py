"""输出命名与 JPG/PNG 导出（成员 A 负责，Day 1 实现）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from .constants import (
    DEFAULT_JPEG_QUALITY,
    DEFAULT_JPG_BACKGROUND,
    DEFAULT_PNG_COMPRESS_LEVEL,
    EXPORT_FORMATS,
    JPEG_QUALITY_MAX,
    JPEG_QUALITY_MIN,
    PNG_COMPRESS_MAX,
    PNG_COMPRESS_MIN,
)


def _resolve_export_format(fmt: str) -> tuple[str, str]:
    """校验导出格式并返回 (扩展名, Pillow 格式名)。"""
    try:
        return EXPORT_FORMATS[fmt]
    except (KeyError, TypeError) as exc:
        raise ValueError(
            f"不支持的导出格式：{fmt!r}，仅支持 JPG / PNG"
        ) from exc


def _normalize_background(background: object) -> tuple[int, int, int]:
    """校验并归一化 RGB 背景色为三元组。"""
    try:
        channels = tuple(background)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError("背景色必须为 3 个 0-255 的整数 RGB 值") from exc

    if len(channels) != 3 or any(
        not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 255
        for value in channels
    ):
        raise ValueError(
            f"背景色必须为 3 个 0-255 的整数 RGB 值，当前为：{background!r}"
        )
    return channels  # type: ignore[return-value]


def _prepare_for_jpeg(
    img: Image.Image, background: tuple[int, int, int]
) -> Image.Image:
    """将图片转换为 JPG 可保存模式，透明区域合成到实色背景。"""
    has_transparency = img.mode in ("RGBA", "LA") or "transparency" in img.info
    if has_transparency:
        rgba = img.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, background)
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        return canvas

    if img.mode in ("RGB", "L"):
        return img
    return img.convert("RGB")


def _prepare_for_png(img: Image.Image) -> Image.Image:
    """将图片转换为 PNG 可保存模式，保留透明通道。"""
    if img.mode in ("1", "L", "LA", "P", "RGB", "RGBA"):
        return img
    if img.mode == "PA":
        return img.convert("RGBA")
    return img.convert("RGB")


def build_output_path(source: Path, output_dir: Path, seq: int, fmt: str) -> Path:
    """生成一个不会覆盖文件的输出路径。

    格式为 ``原名_序号.扩展名``；同名已存在时追加 ``-1``、``-2``……；
    结果不会等于源文件路径，也不会实际创建文件。
    """
    ext, _ = _resolve_export_format(fmt)
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise ValueError(f"批内序号 seq 必须为正整数，当前为：{seq!r}")

    source_path = Path(source)
    out_dir = Path(output_dir)
    source_resolved = source_path.resolve()
    base_name = f"{source_path.stem}_{seq:03d}"

    candidate = out_dir / f"{base_name}{ext}"
    counter = 0
    while candidate.exists() or candidate.resolve() == source_resolved:
        counter += 1
        candidate = out_dir / f"{base_name}-{counter}{ext}"
    return candidate


def save_image(
    img: Image.Image,
    target: Path,
    fmt: str,
    *,
    quality: int = DEFAULT_JPEG_QUALITY,
    compress_level: int = DEFAULT_PNG_COMPRESS_LEVEL,
    background: tuple[int, int, int] = DEFAULT_JPG_BACKGROUND,
) -> Path:
    """按格式与质量参数保存图片，返回实际写入的路径。"""
    if not isinstance(img, Image.Image):
        raise TypeError("img 必须是 PIL.Image.Image 对象")

    _, pillow_format = _resolve_export_format(fmt)

    if (
        isinstance(quality, bool)
        or not isinstance(quality, int)
        or not JPEG_QUALITY_MIN <= quality <= JPEG_QUALITY_MAX
    ):
        raise ValueError(
            f"JPG 质量必须在 {JPEG_QUALITY_MIN}-{JPEG_QUALITY_MAX} 之间，当前为：{quality!r}"
        )
    if (
        isinstance(compress_level, bool)
        or not isinstance(compress_level, int)
        or not PNG_COMPRESS_MIN <= compress_level <= PNG_COMPRESS_MAX
    ):
        raise ValueError(
            f"PNG 压缩级别必须在 {PNG_COMPRESS_MIN}-{PNG_COMPRESS_MAX} 之间，"
            f"当前为：{compress_level!r}"
        )
    rgb_background = _normalize_background(background)

    target_path = Path(target)
    existed_before = target_path.exists()

    if fmt == "JPG":
        working = _prepare_for_jpeg(img, rgb_background)
        save_kwargs: dict[str, object] = {
            "format": pillow_format,
            "quality": quality,
            "optimize": True,
        }
    else:
        working = _prepare_for_png(img)
        # 注意：Pillow 的 optimize=True 会强制把 PNG compress_level 设为 9，
        # 导致 compress_level 参数失效，因此 PNG 只使用 compress_level 控制压缩。
        save_kwargs = {
            "format": pillow_format,
            "compress_level": compress_level,
        }

    # 不传入 exif，导出时剥离原图 EXIF，避免二次旋转与隐私泄露。
    icc_profile = img.info.get("icc_profile")
    if icc_profile:
        save_kwargs["icc_profile"] = icc_profile

    try:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        working.save(target_path, **save_kwargs)
    except Exception:
        if not existed_before:
            try:
                target_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise

    return target_path
