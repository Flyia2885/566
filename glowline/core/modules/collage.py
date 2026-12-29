"""拼接模块（成员 C 负责，N→1）。

依据学校 AI 工具使用规范：如参考 AI 辅助生成的模块样板，须在实习报告中
声明使用的内容与范围并逐处标注。
"""

from __future__ import annotations

from dataclasses import replace

from PIL import Image, ImageChops, ImageDraw

from ..constants import (
    COLLAGE_DRAW_MAX,
    COLLAGE_DRAW_MIN,
    COLLAGE_GRID_MAX,
    COLLAGE_GRID_MIN,
    COLLAGE_MODES,
    DEFAULT_COLLAGE_BACKGROUND,
    DEFAULT_COLLAGE_BORDER,
    DEFAULT_COLLAGE_COLS,
    DEFAULT_COLLAGE_GAP,
    DEFAULT_COLLAGE_MODE,
    DEFAULT_COLLAGE_RADIUS,
    DEFAULT_COLLAGE_ROWS,
)
from ..models import ImageItem, ModuleContext


def _validate_int(value: object, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} 必须为 {minimum}-{maximum} 的整数，当前为：{value!r}")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须在 {minimum}-{maximum} 之间，当前为：{value!r}")
    return value


def _validate_background(value: object) -> tuple[int, int, int]:
    try:
        channels = tuple(value)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError("背景色必须为 3 个 0-255 的整数 RGB 值") from exc
    if len(channels) != 3 or any(
        not isinstance(c, int) or isinstance(c, bool) or not 0 <= c <= 255
        for c in channels
    ):
        raise ValueError(f"背景色必须为 3 个 0-255 的整数 RGB 值，当前为：{value!r}")
    return channels  # type: ignore[return-value]


def _paste_cell(
    canvas: Image.Image,
    cell: Image.Image,
    left: int,
    top: int,
    radius: int,
) -> None:
    """把一张图片按圆角裁剪后贴到画布指定位置，透明区域透出画布背景。"""
    rgba = cell.convert("RGBA")
    w, h = rgba.size
    r = min(radius, min(w, h) // 2)
    if r > 0:
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, w - 1, h - 1), radius=r, fill=255
        )
        rgba.putalpha(ImageChops.multiply(rgba.getchannel("A"), mask))
    canvas.paste(rgba, (left, top), rgba)


def _build_grid(
    items: list[ImageItem],
    rows: int,
    cols: int,
    border: int,
    gap: int,
    radius: int,
    background: tuple[int, int, int],
) -> Image.Image:
    if rows * cols < len(items):
        raise ValueError(
            f"网格容量不足：{rows} 行 × {cols} 列 = {rows * cols} 格，"
            f"无法容纳 {len(items)} 张图片"
        )
    cell_w = max(item.image.width for item in items)
    cell_h = max(item.image.height for item in items)
    canvas_w = border * 2 + cols * cell_w + (cols - 1) * gap
    canvas_h = border * 2 + rows * cell_h + (rows - 1) * gap
    canvas = Image.new("RGB", (canvas_w, canvas_h), background)

    usable_radius = min(radius, min(cell_w, cell_h) // 2)
    for index, item in enumerate(items):
        row, col = divmod(index, cols)
        img = item.image
        scale = min(cell_w / img.width, cell_h / img.height)
        fitted_w = max(1, min(cell_w, round(img.width * scale)))
        fitted_h = max(1, min(cell_h, round(img.height * scale)))
        fitted = img.resize((fitted_w, fitted_h), Image.Resampling.LANCZOS)
        dx = (cell_w - fitted_w) // 2
        dy = (cell_h - fitted_h) // 2
        left = border + col * (cell_w + gap) + dx
        top = border + row * (cell_h + gap) + dy
        _paste_cell(canvas, fitted, left, top, usable_radius)
    return canvas


def _build_long(
    items: list[ImageItem],
    border: int,
    gap: int,
    radius: int,
    background: tuple[int, int, int],
) -> Image.Image:
    max_w = max(item.image.width for item in items)
    canvas_w = max_w + border * 2
    canvas_h = sum(item.image.height for item in items) + border * 2 + gap * (len(items) - 1)
    canvas = Image.new("RGB", (canvas_w, canvas_h), background)

    top = border
    for item in items:
        img = item.image
        left = border + (max_w - img.width) // 2
        _paste_cell(canvas, img, left, top, radius)
        top += img.height + gap
    return canvas


def run(items: list[ImageItem], params: dict, ctx: ModuleContext) -> list[ImageItem]:
    """将图片列表拼接为单张图片（N→1），逐图覆盖不生效。"""
    if not isinstance(params, dict):
        raise ValueError("拼接参数必须为字典")
    if not items:
        raise ValueError("拼接需要至少一张图片")

    mode = params.get("mode", DEFAULT_COLLAGE_MODE)
    if not isinstance(mode, str) or mode not in COLLAGE_MODES:
        raise ValueError(f"不支持的拼接模式：{mode!r}，仅支持 {' / '.join(COLLAGE_MODES)}")

    rows = _validate_int(
        params.get("rows", DEFAULT_COLLAGE_ROWS), "行数 rows",
        COLLAGE_GRID_MIN, COLLAGE_GRID_MAX,
    )
    cols = _validate_int(
        params.get("cols", DEFAULT_COLLAGE_COLS), "列数 cols",
        COLLAGE_GRID_MIN, COLLAGE_GRID_MAX,
    )
    border = _validate_int(
        params.get("border", DEFAULT_COLLAGE_BORDER), "边框宽度 border",
        COLLAGE_DRAW_MIN, COLLAGE_DRAW_MAX,
    )
    gap = _validate_int(
        params.get("gap", DEFAULT_COLLAGE_GAP), "间距 gap",
        COLLAGE_DRAW_MIN, COLLAGE_DRAW_MAX,
    )
    radius = _validate_int(
        params.get("radius", DEFAULT_COLLAGE_RADIUS), "圆角半径 radius",
        COLLAGE_DRAW_MIN, COLLAGE_DRAW_MAX,
    )
    background = _validate_background(
        params.get("background", DEFAULT_COLLAGE_BACKGROUND)
    )

    if mode == "grid":
        canvas = _build_grid(items, rows, cols, border, gap, radius, background)
    else:
        canvas = _build_long(items, border, gap, radius, background)

    first = items[0]
    result = replace(
        first,
        item_id="collage-" + first.item_id,
        image=canvas,
        source_path=first.source_path,
        origin_stem=first.origin_stem,
        seq=1,
    )
    return [result]
