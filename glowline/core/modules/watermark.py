"""水印合成模块（成员 A 负责，Day 2 实现；N→N）。"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..constants import (
    DEFAULT_WATERMARK_COLOR,
    DEFAULT_WATERMARK_OPACITY,
    DEFAULT_WATERMARK_RX,
    DEFAULT_WATERMARK_RY,
    DEFAULT_WATERMARK_SIZE_RATIO,
    DEFAULT_WATERMARK_TYPE,
    WATERMARK_FONT_FILENAME,
    WATERMARK_OPACITY_MAX,
    WATERMARK_OPACITY_MIN,
    WATERMARK_POSITION_MAX,
    WATERMARK_POSITION_MIN,
    WATERMARK_SIZE_RATIO_MAX,
    WATERMARK_SIZE_RATIO_MIN,
    WATERMARK_TYPES,
)
from ..image_io import load_image
from ..models import ImageItem, ModuleContext
from ..watermark_layout import compute_watermark_box

_FONT_PATH = (
    Path(__file__).resolve().parents[2] / "assets" / "fonts" / WATERMARK_FONT_FILENAME
)
_REFERENCE_FONT_SIZE = 100


def _merged_params(
    item: ImageItem, params: dict, ctx: ModuleContext | None
) -> dict:
    """读取当前图片生效的参数：优先使用 ctx.params_for 的逐图合并结果。"""
    if ctx is not None and ctx.params_for is not None:
        merged = ctx.params_for(item.item_id)
        if merged is not None:
            if not isinstance(merged, dict):
                raise ValueError("逐图水印参数必须为字典")
            return merged

    if not isinstance(params, dict):
        raise ValueError("水印参数必须为字典")
    return params


def _validate_number(
    value: object,
    name: str,
    min_value: float,
    max_value: float,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"{name} 必须为 {min_value:.2f}-{max_value:.2f} 之间的数字，当前为：{value!r}"
        )
    number = float(value)
    if not min_value <= number <= max_value:
        raise ValueError(
            f"{name} 必须在 {min_value:.2f}-{max_value:.2f} 之间，当前为：{value!r}"
        )
    return number


def _validate_color(value: object) -> tuple[int, int, int]:
    try:
        channels = tuple(value)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError("水印颜色必须为 3 个 0-255 的整数 RGB 值") from exc
    if len(channels) != 3 or any(
        not isinstance(channel, int)
        or isinstance(channel, bool)
        or not 0 <= channel <= 255
        for channel in channels
    ):
        raise ValueError(
            f"水印颜色必须为 3 个 0-255 的整数 RGB 值，当前为：{value!r}"
        )
    return channels  # type: ignore[return-value]


def _load_font(font_path: Path, size: int) -> ImageFont.FreeTypeFont:
    if not font_path.is_file():
        raise FileNotFoundError(f"缺少随包字体文件：{font_path}")
    try:
        return ImageFont.truetype(str(font_path), size)
    except OSError as exc:
        raise ValueError(f"无法加载随包字体：{font_path}：{exc}") from exc


def _render_text_layer(
    text: str,
    raw_bbox: tuple[int, int, int, int],
    target_w: int,
    target_h: int,
    color: tuple[int, int, int],
    opacity: float,
) -> Image.Image:
    raw_w = raw_bbox[2] - raw_bbox[0]
    raw_h = raw_bbox[3] - raw_bbox[1]
    render_size = max(1, round(_REFERENCE_FONT_SIZE * target_h / raw_h))
    font = _load_font(_FONT_PATH, render_size)
    bbox = font.getbbox(text)
    layer_w = max(1, bbox[2] - bbox[0])
    layer_h = max(1, bbox[3] - bbox[1])

    layer = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    alpha = max(0, min(255, round(opacity * 255)))
    draw.text(
        (-bbox[0], -bbox[1]),
        text,
        font=font,
        fill=(color[0], color[1], color[2], alpha),
    )
    if layer.size != (target_w, target_h):
        layer = layer.resize((target_w, target_h), Image.Resampling.LANCZOS)
    return layer


def _apply_opacity(layer: Image.Image, opacity: float) -> Image.Image:
    if opacity >= 1.0:
        return layer
    alpha = layer.getchannel("A").point(lambda value: round(value * opacity))
    layer.putalpha(alpha)
    return layer


def _composite(
    base: Image.Image, layer: Image.Image, left: int, top: int
) -> Image.Image:
    if base.mode == "RGB":
        canvas = base.convert("RGBA")
        canvas.alpha_composite(layer, dest=(left, top))
        return canvas.convert("RGB")
    if base.mode == "RGBA":
        canvas = base.copy()
        canvas.alpha_composite(layer, dest=(left, top))
        return canvas

    has_alpha = base.mode in ("LA", "PA") or "transparency" in base.info
    canvas = base.convert("RGBA")
    canvas.alpha_composite(layer, dest=(left, top))
    if has_alpha:
        return canvas
    return canvas.convert("RGB")


def run(items: list[ImageItem], params: dict, ctx: ModuleContext) -> list[ImageItem]:
    """对图片列表逐张合成文字或图片水印。

    契约要点：
    - 通过 ctx.params_for(item.item_id) 读取合并逐图覆盖后的参数；
    - 文字水印使用随包分发的开源字体，不依赖系统字体路径；
    - 位置与尺寸必须调用 core.watermark_layout.compute_watermark_box；
    - 按 opacity 做 alpha 合成，水印固定为单个实例。
    """
    results: list[ImageItem] = []
    for item in items:
        merged = _merged_params(item, params, ctx)

        wm_type = merged.get("type", DEFAULT_WATERMARK_TYPE)
        if not isinstance(wm_type, str) or wm_type not in WATERMARK_TYPES:
            raise ValueError(
                f"不支持的水印类型：{wm_type!r}，仅支持 {' / '.join(WATERMARK_TYPES)}"
            )

        size_ratio = _validate_number(
            merged.get("size_ratio", DEFAULT_WATERMARK_SIZE_RATIO),
            "水印大小比例 size_ratio",
            WATERMARK_SIZE_RATIO_MIN,
            WATERMARK_SIZE_RATIO_MAX,
        )
        opacity = _validate_number(
            merged.get("opacity", DEFAULT_WATERMARK_OPACITY),
            "水印透明度 opacity",
            WATERMARK_OPACITY_MIN,
            WATERMARK_OPACITY_MAX,
        )
        rx = _validate_number(
            merged.get("rx", DEFAULT_WATERMARK_RX),
            "水印横坐标 rx",
            WATERMARK_POSITION_MIN,
            WATERMARK_POSITION_MAX,
        )
        ry = _validate_number(
            merged.get("ry", DEFAULT_WATERMARK_RY),
            "水印纵坐标 ry",
            WATERMARK_POSITION_MIN,
            WATERMARK_POSITION_MAX,
        )
        color = _validate_color(merged.get("color", DEFAULT_WATERMARK_COLOR))

        if wm_type == "text":
            text = merged.get("text", "")
            if not isinstance(text, str):
                raise ValueError("水印文字 text 必须为字符串")
            if not text or opacity == 0.0:
                results.append(replace(item, image=item.image))
                continue

            font = _load_font(_FONT_PATH, _REFERENCE_FONT_SIZE)
            raw_bbox = font.getbbox(text)
            raw_w = raw_bbox[2] - raw_bbox[0]
            raw_h = raw_bbox[3] - raw_bbox[1]
            if raw_w <= 0 or raw_h <= 0:
                results.append(replace(item, image=item.image))
                continue

            left, top, target_w, target_h = compute_watermark_box(
                item.image.width,
                item.image.height,
                raw_w,
                raw_h,
                size_ratio,
                rx,
                ry,
            )
            layer = _render_text_layer(
                text, raw_bbox, target_w, target_h, color, opacity
            )
        else:
            raw_path = merged.get("image_path")
            if not isinstance(raw_path, (str, Path)) or not str(raw_path).strip():
                raise ValueError("图片水印（type='image'）必须提供 image_path")
            if opacity == 0.0:
                results.append(replace(item, image=item.image))
                continue

            watermark_image = load_image(raw_path).convert("RGBA")
            left, top, target_w, target_h = compute_watermark_box(
                item.image.width,
                item.image.height,
                watermark_image.width,
                watermark_image.height,
                size_ratio,
                rx,
                ry,
            )
            layer = watermark_image
            if layer.size != (target_w, target_h):
                layer = layer.resize((target_w, target_h), Image.Resampling.LANCZOS)
            layer = _apply_opacity(layer, opacity)

        results.append(
            replace(item, image=_composite(item.image, layer, left, top))
        )
    return results
