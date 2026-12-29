"""按比例居中裁剪模块（成员 A 负责，Day 2 实现；N→N）。"""

from __future__ import annotations

from dataclasses import replace

from ..constants import CROP_RATIOS, DEFAULT_CROP_RATIO
from ..models import ImageItem, ModuleContext


def _merged_params(
    item: ImageItem, params: dict, ctx: ModuleContext | None
) -> dict:
    """读取当前图片生效的参数：优先使用 ctx.params_for 的逐图合并结果。"""
    if ctx is not None and ctx.params_for is not None:
        merged = ctx.params_for(item.item_id)
        if merged is not None:
            if not isinstance(merged, dict):
                raise ValueError("逐图裁剪参数必须为字典")
            return merged

    if not isinstance(params, dict):
        raise ValueError("裁剪参数必须为字典")
    return params


def _validate_ratio(ratio: object) -> str:
    if not isinstance(ratio, str) or ratio not in CROP_RATIOS:
        allowed = " / ".join(CROP_RATIOS)
        raise ValueError(f"不支持的裁剪比例：{ratio!r}，仅支持 {allowed}")
    return ratio


def _compute_crop_box(
    width: int, height: int, ratio_spec: tuple[int, int]
) -> tuple[int, int, int, int]:
    """按契约第 6.3 节计算最大居中裁剪框 (left, top, right, bottom)。"""
    ratio_w, ratio_h = ratio_spec

    if width * ratio_h > height * ratio_w:
        crop_h = height
        crop_w = (height * ratio_w) // ratio_h
    else:
        crop_w = width
        crop_h = (width * ratio_h) // ratio_w

    crop_w = min(width, max(1, crop_w))
    crop_h = min(height, max(1, crop_h))

    left = (width - crop_w) // 2
    top = (height - crop_h) // 2
    return left, top, left + crop_w, top + crop_h


def run(items: list[ImageItem], params: dict, ctx: ModuleContext) -> list[ImageItem]:
    """对图片列表逐张执行按比例居中裁剪。

    契约要点：
    - 通过 ctx.params_for(item.item_id) 读取合并逐图覆盖后的参数；
    - ratio 取值来自 core.constants.CROP_RATIOS，取最大居中裁剪区域；
    - 不放大图片，整数像素向下取整，裁剪尺寸最小为 1；
    - 裁剪在水印之前执行。
    """
    results: list[ImageItem] = []
    for item in items:
        merged = _merged_params(item, params, ctx)
        ratio = _validate_ratio(merged.get("ratio", DEFAULT_CROP_RATIO))
        ratio_spec = CROP_RATIOS[ratio]
        if ratio_spec is None:
            results.append(replace(item, image=item.image))
            continue

        box = _compute_crop_box(item.image.width, item.image.height, ratio_spec)
        if box == (0, 0, item.image.width, item.image.height):
            results.append(replace(item, image=item.image))
            continue

        results.append(replace(item, image=item.image.crop(box)))
    return results
