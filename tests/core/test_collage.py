"""collage 模块的 Day 3 测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from glowline.core.models import ImageItem, ModuleContext
from glowline.core.modules import collage


def _make_items(count: int, size: tuple[int, int] = (40, 20)) -> list[ImageItem]:
    return [
        ImageItem(
            item_id=f"id{i}",
            image=Image.new("RGB", size, (i * 30 + 10, 40, 40)),
            source_path=Path(f"source/p{i}.jpg"),
            origin_stem=f"p{i}",
            seq=i + 1,
        )
        for i in range(count)
    ]


def test_grid_basic_size_and_identity():
    items = _make_items(4)
    params = {
        "mode": "grid", "rows": 2, "cols": 2,
        "border": 0, "gap": 0, "radius": 0, "background": [255, 255, 255],
    }
    out = collage.run(items, params, ModuleContext())
    assert len(out) == 1
    assert out[0].image.size == (80, 40)
    assert out[0].item_id == "collage-id0"
    assert out[0].origin_stem == "p0"
    assert out[0].seq == 1
    assert out[0].source_path == items[0].source_path


def test_grid_draw_params():
    items = _make_items(4)
    params = {
        "mode": "grid", "rows": 2, "cols": 2,
        "border": 5, "gap": 10, "radius": 8, "background": [255, 0, 0],
    }
    out = collage.run(items, params, ModuleContext())
    img = out[0].image
    assert img.size == (5 * 2 + 40 * 2 + 10, 5 * 2 + 20 * 2 + 10)
    assert img.getpixel((0, 0)) == (255, 0, 0)
    assert img.getpixel((img.width - 1, img.height - 1)) == (255, 0, 0)
    assert img.getpixel((5, 5)) == (255, 0, 0)


def test_grid_capacity_error():
    with pytest.raises(ValueError, match="网格容量不足"):
        collage.run(_make_items(5), {"mode": "grid", "rows": 2, "cols": 2}, ModuleContext())


def test_long_mode_size():
    items = _make_items(3, (40, 20))
    params = {
        "mode": "long", "border": 4, "gap": 6,
        "radius": 0, "background": [0, 0, 0],
    }
    out = collage.run(items, params, ModuleContext())
    assert out[0].image.size == (40 + 4 * 2, 20 * 3 + 6 * 2 + 4 * 2)


def test_empty_items_error():
    with pytest.raises(ValueError, match="至少一张"):
        collage.run([], {}, ModuleContext())
