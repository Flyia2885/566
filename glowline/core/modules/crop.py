"""按比例居中裁剪模块（成员 A 负责，Day 2 实现；N→N）。"""

from __future__ import annotations

from ..models import ImageItem, ModuleContext


def run(items: list[ImageItem], params: dict, ctx: ModuleContext) -> list[ImageItem]:
    """对图片列表逐张执行按比例居中裁剪。

    契约要点：
    - 通过 ctx.params_for(item.item_id) 读取合并逐图覆盖后的参数；
    - ratio 取值来自 core.constants.CROP_RATIOS，取最大居中裁剪区域；
    - 不放大图片，整数像素向下取整，裁剪尺寸最小为 1；
    - 裁剪在水印之前执行。
    """
    raise NotImplementedError("Day 2 待实现：裁剪模块 run")
