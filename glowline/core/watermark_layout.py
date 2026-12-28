"""水印共享布局函数（成员 A 提供，B 预览与 A 导出共用，Day 2 实现）。"""

from __future__ import annotations


def compute_watermark_box(
    img_w: int,
    img_h: int,
    wm_raw_w: int,
    wm_raw_h: int,
    size_ratio: float,
    rx: float,
    ry: float,
) -> tuple[int, int, int, int]:
    """计算水印最终绘制矩形，返回 (left, top, width, height)。

    实现步骤按接口契约第 7.2 节：
    1. target_h = max(1, round(size_ratio * min(img_w, img_h)))；
    2. target_w = max(1, round(target_h * wm_raw_w / wm_raw_h))；
    3. 若 target_w > img_w 或 target_h > img_h，等比缩小到图片内；
    4. 根据中心点 (rx, ry) 计算 left/top，并夹紧到图片内部。

    注意：B 的预览与 A 的导出必须共同调用本函数，不允许在 UI 层另写一套换算。
    """
    raise NotImplementedError("Day 2 待实现：compute_watermark_box")
