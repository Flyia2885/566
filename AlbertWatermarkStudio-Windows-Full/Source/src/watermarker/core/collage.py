"""纯 Pillow 图片拼接：布局、外边框、背景色、圆角和间距。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from PIL import Image, ImageDraw, ImageOps

LAYOUTS = {
    "横排": "horizontal",
    "竖排": "vertical",
    "网格": "grid",
}


@dataclass(frozen=True)
class CollageParams:
    """拼接绘制参数；边框宽度指画布最外圈边框。"""

    enabled: bool = False
    layout: str = "horizontal"
    border_width: int = 20
    background_color: tuple[int, int, int] = (255, 255, 255)
    corner_radius: int = 16
    spacing: int = 20


def _grid_shape(count: int, layout: str) -> tuple[int, int]:
    if layout == "horizontal":
        return 1, count
    if layout == "vertical":
        return count, 1
    columns = math.ceil(math.sqrt(count))
    return math.ceil(count / columns), columns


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
    """把多张图片绘制成一张拼接图。

    网格布局列数为 ``ceil(sqrt(n))``；所有单元格等大且保持原图比例。
    该函数只依赖传入图片和绘制参数，不读写文件，也不依赖 GUI。
    """
    sources = list(images)
    if not sources:
        raise ValueError("拼接至少需要一张图片")
    if cell_size[0] <= 0 or cell_size[1] <= 0:
        raise ValueError("拼接单元格尺寸必须大于零")

    border = max(0, int(params.border_width))
    spacing = max(0, int(params.spacing))
    rows, columns = _grid_shape(len(sources), params.layout)
    width = border * 2 + columns * cell_size[0] + (columns - 1) * spacing
    height = border * 2 + rows * cell_size[1] + (rows - 1) * spacing
    canvas = Image.new("RGBA", (width, height), (*params.background_color, 255))

    for index, source in enumerate(sources):
        row, column = divmod(index, columns)
        x = border + column * (cell_size[0] + spacing)
        y = border + row * (cell_size[1] + spacing)
        tile = _rounded_tile(source, cell_size, params)
        canvas.alpha_composite(tile, (x, y))
    return canvas


def collage_from_dict(data: dict | None) -> CollageParams:
    """从界面参数快照创建拼接参数。"""
    data = data or {}
    color = data.get("collage_background", [255, 255, 255])
    if not isinstance(color, (list, tuple)) or len(color) != 3:
        color = (255, 255, 255)
    return CollageParams(
        enabled=bool(data.get("collage_enabled", False)),
        layout=LAYOUTS.get(data.get("collage_layout", "横排"), "horizontal"),
        border_width=max(0, int(data.get("collage_border", 20))),
        background_color=tuple(max(0, min(255, int(v))) for v in color),
        corner_radius=max(0, int(data.get("collage_radius", 16))),
        spacing=max(0, int(data.get("collage_spacing", 20))),
    )
