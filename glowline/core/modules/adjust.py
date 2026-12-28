"""调色模块（成员 A 负责，Day 2 实现；N→N）。"""

from __future__ import annotations

from ..models import ImageItem, ModuleContext


def run(items: list[ImageItem], params: dict, ctx: ModuleContext) -> list[ImageItem]:
    """对图片列表逐张执行亮度/对比度/饱和度调色。

    契约要点：
    - 通过 ctx.params_for(item.item_id) 读取合并逐图覆盖后的参数；
    - 执行顺序固定：亮度 → 对比度 → 饱和度；
    - RGBA 等带 alpha 的图片只处理 RGB 颜色通道，不改变透明通道；
    - 返回新的图片列表，不修改传入的参数字典。
    """
    raise NotImplementedError("Day 2 待实现：调色模块 run")
