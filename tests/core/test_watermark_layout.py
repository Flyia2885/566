"""水印共享布局函数测试。"""

from __future__ import annotations

import pytest

from glowline.core.watermark_layout import compute_watermark_box


def test_compute_watermark_box_basic_center() -> None:
    assert compute_watermark_box(400, 300, 200, 100, 0.1, 0.5, 0.5) == (
        170,
        135,
        60,
        30,
    )


def test_compute_watermark_box_clamps_to_image_edges() -> None:
    assert compute_watermark_box(400, 300, 200, 100, 0.1, 0.0, 0.0) == (
        0,
        0,
        60,
        30,
    )
    assert compute_watermark_box(400, 300, 200, 100, 0.1, 1.0, 1.0) == (
        340,
        270,
        60,
        30,
    )


def test_compute_watermark_box_shrinks_wide_watermark() -> None:
    assert compute_watermark_box(100, 100, 1000, 100, 0.5, 0.5, 0.5) == (
        0,
        45,
        100,
        10,
    )


def test_compute_watermark_box_minimum_one_pixel() -> None:
    left, top, width, height = compute_watermark_box(10, 10, 1, 1000, 0.01, 0.5, 0.5)
    assert (width, height) == (1, 1)
    assert 0 <= left <= 9
    assert 0 <= top <= 9


def test_compute_watermark_box_aspect_ratio() -> None:
    # 目标高度 = 0.2 * min(200, 100) = 20；原始宽高比 40:20 -> 宽度 40
    assert compute_watermark_box(200, 100, 40, 20, 0.2, 0.5, 0.5) == (
        80,
        40,
        40,
        20,
    )


@pytest.mark.parametrize(
    "args",
    [
        (0, 100, 10, 10, 0.1, 0.5, 0.5),
        (100, 0, 10, 10, 0.1, 0.5, 0.5),
        (100, 100, 0, 10, 0.1, 0.5, 0.5),
        (100, 100, 10, 0, 0.1, 0.5, 0.5),
        (100, 100, 10, 10, 0.001, 0.5, 0.5),
        (100, 100, 10, 10, 0.6, 0.5, 0.5),
        (100, 100, 10, 10, 0.1, -0.1, 0.5),
        (100, 100, 10, 10, 0.1, 0.5, 1.1),
        (100, 100, 10, 10, True, 0.5, 0.5),
    ],
)
def test_compute_watermark_box_validates_inputs(args: tuple) -> None:
    with pytest.raises(ValueError):
        compute_watermark_box(*args)
