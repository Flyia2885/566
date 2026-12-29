"""纯 Pillow 图片拼接：规则布局、自由拖拽布局与绘制参数。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from PIL import Image, ImageDraw, ImageOps

LAYOUTS = {
    "横排": "horizontal",
    "竖排": "vertical",
    "网格": "grid",
    "自由拖拽": "free",
}

FreePosition = tuple[float, float] | None


@dataclass(frozen=True)
class CollageParams:
    """拼接绘制参数；自由坐标是各图片左上角的归一化可移动范围。"""

    enabled: bool = False
    layout: str = "horizontal"
    border_width: int = 20
    background_color: tuple[int, int, int] = (255, 255, 255)
    corner_radius: int = 16
    spacing: int = 20
    free_positions: tuple[FreePosition, ...] = ()


def _grid_shape(count: int, layout: str) -> tuple[int, int]:
    if layout == "horizontal":
        return 1, count
    if layout == "vertical":
        return count, 1
    columns = math.ceil(math.sqrt(count))
    rows = math.ceil(count / columns)
    if layout == "free":
        # 自由画布至少为 2×2：两张图也有完整的垂直移动空间，而非只能横拖。
        rows = max(2, rows)
        columns = max(2, columns)
    return rows, columns


def _position(value) -> FreePosition:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    try:
        return (
            max(0.0, min(1.0, float(value[0]))),
            max(0.0, min(1.0, float(value[1]))),
        )
    except (TypeError, ValueError):
        return None


def collage_geometry(
    count: int,
    params: CollageParams,
    cell_size: tuple[int, int] = (900, 900),
) -> tuple[tuple[int, int], list[tuple[int, int, int, int]]]:
    """返回画布尺寸和各图片矩形，供绘制与 GUI 拖拽命中测试共用。"""
    if count < 1:
        raise ValueError("拼接至少需要一张图片")
    if cell_size[0] <= 0 or cell_size[1] <= 0:
        raise ValueError("拼接单元格尺寸必须大于零")

    border = max(0, int(params.border_width))
    spacing = max(0, int(params.spacing))
    rows, columns = _grid_shape(count, params.layout)
    inner_w = columns * cell_size[0] + (columns - 1) * spacing
    inner_h = rows * cell_size[1] + (rows - 1) * spacing
    width = border * 2 + inner_w
    height = border * 2 + inner_h
    movable_w = inner_w - cell_size[0]
    movable_h = inner_h - cell_size[1]

    rects = []
    for index in range(count):
        row, column = divmod(index, columns)
        x = border + column * (cell_size[0] + spacing)
        y = border + row * (cell_size[1] + spacing)
        if params.layout == "free" and index < len(params.free_positions):
            position = _position(params.free_positions[index])
            if position is not None:
                x = border + round(position[0] * movable_w)
                y = border + round(position[1] * movable_h)
        rects.append((x, y, cell_size[0], cell_size[1]))
    return (width, height), rects


def _rounded_tile(img: Image.Image, size: tuple[int, int], params: CollageParams) -> Image.Image:
    """等比完整放入单元格，不裁切图片，再绘制圆角。"""
    cell = Image.new("RGBA", size, (*params.background_color, 255))
    source = ImageOps.exif_transpose(img).convert("RGBA")
    fitted = ImageOps.contain(source, size, Image.Resampling.LANCZOS)
    x = (size[0] - fitted.width) // 2
    y = (size[1] - fitted.height) // 2
    cell.alpha_composite(fitted, (x, y))

    radius = max(0, min(int(params.corner_radius), min(size) // 2))
    if radius == 0:
        return cell
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    cell.putalpha(mask)
    return cell


def create_collage(
    images: Iterable[Image.Image],
    params: CollageParams,
    cell_size: tuple[int, int] = (900, 900),
) -> Image.Image:
    """把多张图片绘制成一张拼接图；自由布局允许重叠，后图覆盖先图。"""
    sources = list(images)
    (width, height), rects = collage_geometry(len(sources), params, cell_size)
    canvas = Image.new("RGBA", (width, height), (*params.background_color, 255))

    for source, (x, y, w, h) in zip(sources, rects):
        tile = _rounded_tile(source, (w, h), params)
        canvas.alpha_composite(tile, (x, y))
    return canvas


def collage_from_dict(data: dict | None) -> CollageParams:
    """从界面参数快照创建拼接参数。"""
    data = data or {}
    color = data.get("collage_background", [255, 255, 255])
    if not isinstance(color, (list, tuple)) or len(color) != 3:
        color = (255, 255, 255)
    raw_positions = data.get("collage_free_positions", [])
    if not isinstance(raw_positions, (list, tuple)):
        raw_positions = []
    return CollageParams(
        enabled=bool(data.get("collage_enabled", False)),
        layout=LAYOUTS.get(data.get("collage_layout", "横排"), "horizontal"),
        border_width=max(0, int(data.get("collage_border", 20))),
        background_color=tuple(max(0, min(255, int(v))) for v in color),
        corner_radius=max(0, int(data.get("collage_radius", 16))),
        spacing=max(0, int(data.get("collage_spacing", 20))),
        free_positions=tuple(_position(value) for value in raw_positions),
    )
