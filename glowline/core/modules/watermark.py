"""水印合成模块（成员 A 负责，Day 2 实现；N→N）。"""

from __future__ import annotations

from ..models import ImageItem, ModuleContext


def run(items: list[ImageItem], params: dict, ctx: ModuleContext) -> list[ImageItem]:
    """对图片列表逐张合成文字或图片水印。

    契约要点：
    - 通过 ctx.params_for(item.item_id) 读取合并逐图覆盖后的参数；
    - 文字水印使用随包分发的开源字体，不依赖系统字体路径；
    - 位置与尺寸必须调用 core.watermark_layout.compute_watermark_box；
    - 按 opacity 做 alpha 合成，水印固定为单个实例。
    """
    raise NotImplementedError("Day 2 待实现：水印模块 run")
