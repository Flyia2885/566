"""基础调色：用 RGB 仿射矩阵实现亮度、对比度和饱和度。

只处理颜色，不提供滤镜库。三个参数按“亮度 → 对比度 → 饱和度”
组合成一个 3×4 矩阵，导出时对原图执行一次变换，避免重复处理损失画质。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from PIL import Image

Matrix3 = tuple[tuple[float, float, float], ...]


@dataclass(frozen=True)
class ColorAdjustments:
    """调色参数，1.0 为原始效果，界面滑杆 50～150 对应 0.5～1.5。"""

    brightness: float = 1.0
    contrast: float = 1.0
    saturation: float = 1.0

    @property
    def is_identity(self) -> bool:
        return all(
            abs(value - 1.0) < 1e-9
            for value in (self.brightness, self.contrast, self.saturation)
        )


def _matmul(a: Matrix3, b: Matrix3) -> Matrix3:
    return tuple(
        tuple(sum(a[row][k] * b[k][col] for k in range(3)) for col in range(3))
        for row in range(3)
    )


def color_matrix(params: ColorAdjustments) -> tuple[float, ...]:
    """返回 Pillow ``Image.convert`` 使用的 3×4 RGB 矩阵。"""
    brightness = max(0.0, float(params.brightness))
    contrast = max(0.0, float(params.contrast))
    saturation = max(0.0, float(params.saturation))

    brightness_m: Matrix3 = (
        (brightness, 0.0, 0.0),
        (0.0, brightness, 0.0),
        (0.0, 0.0, brightness),
    )
    contrast_m: Matrix3 = (
        (contrast, 0.0, 0.0),
        (0.0, contrast, 0.0),
        (0.0, 0.0, contrast),
    )
    # Rec.601 亮度系数；saturation=1 时为单位矩阵，0 时为灰度图。
    saturation_m: Matrix3 = (
        (0.299 + 0.701 * saturation, 0.587 * (1 - saturation), 0.114 * (1 - saturation)),
        (0.299 * (1 - saturation), 0.587 + 0.413 * saturation, 0.114 * (1 - saturation)),
        (0.299 * (1 - saturation), 0.587 * (1 - saturation), 0.114 + 0.886 * saturation),
    )
    matrix = _matmul(saturation_m, _matmul(contrast_m, brightness_m))
    offset = 128.0 * (1.0 - contrast)
    return tuple(value for row in matrix for value in (*row, offset))


def apply_adjustments(img: Image.Image, params: ColorAdjustments | None) -> Image.Image:
    """应用调色并保留 alpha 通道；输入图不会被修改。"""
    if params is None or params.is_identity:
        return img.copy()
    rgba = img.convert("RGBA")
    alpha = rgba.getchannel("A")
    adjusted = rgba.convert("RGB").convert("RGB", color_matrix(params))
    adjusted = adjusted.convert("RGBA")
    adjusted.putalpha(alpha)
    return adjusted


def adjustments_from_dict(data: dict | None) -> ColorAdjustments:
    """从界面快照读取 0～100 的整数值，100 表示不调整。"""
    data = data or {}
    return ColorAdjustments(
        brightness=max(0, min(200, int(data.get("brightness", 100)))) / 100,
        contrast=max(0, min(200, int(data.get("contrast", 100)))) / 100,
        saturation=max(0, min(200, int(data.get("saturation", 100)))) / 100,
    )
