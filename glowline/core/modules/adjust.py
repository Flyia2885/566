"""调色模块（成员 A 负责，Day 2 实现；N→N）。"""

from __future__ import annotations

from dataclasses import replace

from PIL import Image, ImageEnhance

from ..constants import ADJUST_MAX, ADJUST_MIN, DEFAULT_ADJUST
from ..models import ImageItem, ModuleContext


def _merged_params(
    item: ImageItem, params: dict, ctx: ModuleContext | None
) -> dict:
    """读取当前图片生效的参数：优先使用 ctx.params_for 的逐图合并结果。"""
    if ctx is not None and ctx.params_for is not None:
        merged = ctx.params_for(item.item_id)
        if merged is not None:
            if not isinstance(merged, dict):
                raise ValueError("逐图调色参数必须为字典")
            return merged

    if not isinstance(params, dict):
        raise ValueError("调色参数必须为字典")
    return params


def _validate_factor(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"{name} 必须为 {ADJUST_MIN:.1f}-{ADJUST_MAX:.1f} 的数字，当前为：{value!r}"
        )
    factor = float(value)
    if not ADJUST_MIN <= factor <= ADJUST_MAX:
        raise ValueError(
            f"{name} 必须在 {ADJUST_MIN:.1f}-{ADJUST_MAX:.1f} 之间，当前为：{value!r}"
        )
    return factor


def _enhance_color(
    image: Image.Image, brightness: float, contrast: float, saturation: float
) -> Image.Image:
    """按固定顺序执行 亮度 → 对比度 → 饱和度，返回处理后的图像。"""
    result = image
    if brightness != 1.0:
        result = ImageEnhance.Brightness(result).enhance(brightness)
    if contrast != 1.0:
        result = ImageEnhance.Contrast(result).enhance(contrast)
    if saturation != 1.0 and result.mode == "RGB":
        result = ImageEnhance.Color(result).enhance(saturation)
    return result


def _adjust_image(
    image: Image.Image, brightness: float, contrast: float, saturation: float
) -> Image.Image:
    if brightness == 1.0 and contrast == 1.0 and saturation == 1.0:
        return image

    mode = image.mode
    if mode in ("RGB", "L"):
        return _enhance_color(image, brightness, contrast, saturation)
    if mode == "RGBA":
        red, green, blue, alpha = image.split()
        color = Image.merge("RGB", (red, green, blue))
        adjusted = _enhance_color(color, brightness, contrast, saturation)
        new_red, new_green, new_blue = adjusted.split()
        return Image.merge("RGBA", (new_red, new_green, new_blue, alpha))
    if mode == "LA":
        gray, alpha = image.split()
        adjusted = _enhance_color(gray, brightness, contrast, saturation)
        return Image.merge("LA", (adjusted, alpha))

    has_alpha = mode == "PA" or "transparency" in image.info
    rgba = image.convert("RGBA")
    red, green, blue, alpha = rgba.split()
    color = Image.merge("RGB", (red, green, blue))
    adjusted = _enhance_color(color, brightness, contrast, saturation)
    new_red, new_green, new_blue = adjusted.split()
    if has_alpha:
        return Image.merge("RGBA", (new_red, new_green, new_blue, alpha))
    return Image.merge("RGB", (new_red, new_green, new_blue))


def run(items: list[ImageItem], params: dict, ctx: ModuleContext) -> list[ImageItem]:
    """对图片列表逐张执行亮度/对比度/饱和度调色。

    契约要点：
    - 通过 ctx.params_for(item.item_id) 读取合并逐图覆盖后的参数；
    - 执行顺序固定：亮度 → 对比度 → 饱和度；
    - RGBA 等带 alpha 的图片只处理 RGB 颜色通道，不改变透明通道；
    - 返回新的图片列表，不修改传入的参数字典。
    """
    results: list[ImageItem] = []
    for item in items:
        merged = _merged_params(item, params, ctx)
        brightness = _validate_factor(
            merged.get("brightness", DEFAULT_ADJUST), "亮度 brightness"
        )
        contrast = _validate_factor(
            merged.get("contrast", DEFAULT_ADJUST), "对比度 contrast"
        )
        saturation = _validate_factor(
            merged.get("saturation", DEFAULT_ADJUST), "饱和度 saturation"
        )
        new_image = _adjust_image(item.image, brightness, contrast, saturation)
        results.append(replace(item, image=new_image))
    return results
