"""水印共享布局函数（成员 A 提供，B 预览与 A 导出共用，Day 2 实现）。"""

from __future__ import annotations

from .constants import (
    WATERMARK_POSITION_MAX,
    WATERMARK_POSITION_MIN,
    WATERMARK_SIZE_RATIO_MAX,
    WATERMARK_SIZE_RATIO_MIN,
)


def _require_positive_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} 必须为正整数，当前为：{value!r}")
    return value


def _require_float_in_range(
    value: object, name: str, min_value: float, max_value: float
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"{name} 必须为 {min_value}-{max_value} 之间的数字，当前为：{value!r}"
        )
    number = float(value)
    if not min_value <= number <= max_value:
        raise ValueError(
            f"{name} 必须在 {min_value}-{max_value} 之间，当前为：{value!r}"
        )
    return number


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
    img_w = _require_positive_int(img_w, "图片宽度 img_w")
    img_h = _require_positive_int(img_h, "图片高度 img_h")
    wm_raw_w = _require_positive_int(wm_raw_w, "水印原始宽度 wm_raw_w")
    wm_raw_h = _require_positive_int(wm_raw_h, "水印原始高度 wm_raw_h")
    size_ratio = _require_float_in_range(
        size_ratio,
        "水印大小比例 size_ratio",
        WATERMARK_SIZE_RATIO_MIN,
        WATERMARK_SIZE_RATIO_MAX,
    )
    rx = _require_float_in_range(
        rx, "水印横坐标 rx", WATERMARK_POSITION_MIN, WATERMARK_POSITION_MAX
    )
    ry = _require_float_in_range(
        ry, "水印纵坐标 ry", WATERMARK_POSITION_MIN, WATERMARK_POSITION_MAX
    )

    target_h = max(1, round(size_ratio * min(img_w, img_h)))
    target_w = max(1, round(target_h * wm_raw_w / wm_raw_h))

    if target_w > img_w:
        scale = img_w / target_w
        target_w = img_w
        target_h = max(1, round(target_h * scale))

    if target_h > img_h:
        scale = img_h / target_h
        target_h = img_h
        target_w = max(1, round(target_w * scale))

    target_w = min(target_w, img_w)
    target_h = min(target_h, img_h)

    left = round(rx * img_w - target_w / 2)
    top = round(ry * img_h - target_h / 2)
    left = min(max(left, 0), img_w - target_w)
    top = min(max(top, 0), img_h - target_h)

    return int(left), int(top), int(target_w), int(target_h)
