"""成员 A Day 2 单图全链路测试：调色 → 裁剪 → 水印 → 导出。"""

from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image

from glowline.core.exporter import build_output_path, save_image
from glowline.core.image_io import load_image
from glowline.core.models import ImageItem, ModuleContext
from glowline.core.modules import adjust, crop, watermark


def test_single_image_full_chain_adjust_crop_watermark_export(tmp_path: Path) -> None:
    source_path = tmp_path / "输入" / "测试照片.png"
    source_path.parent.mkdir(parents=True, exist_ok=True)

    original = Image.new("RGB", (240, 160), (20, 40, 60))
    for x in range(120):
        for y in range(160):
            original.putpixel((x, y), (200, 80, 60))
    original.save(source_path)
    original_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()

    item = ImageItem(
        item_id="photo-1",
        image=load_image(source_path),
        source_path=source_path,
        origin_stem=source_path.stem,
        seq=1,
    )
    ctx = ModuleContext()

    items = adjust.run(
        [item],
        {"enabled": True, "brightness": 1.1, "contrast": 1.05, "saturation": 0.8},
        ctx,
    )
    items = crop.run(items, {"enabled": True, "ratio": "4:3"}, ctx)
    items = watermark.run(
        items,
        {
            "enabled": True,
            "type": "text",
            "text": "光影",
            "size_ratio": 0.15,
            "color": [255, 255, 0],
            "opacity": 0.9,
            "rx": 0.8,
            "ry": 0.8,
        },
        ctx,
    )

    final_image = items[0].image
    # 240x160 按 4:3 裁剪：W*3 > H*4，高度 160，宽度 floor(160*4/3)=213
    assert final_image.size == (213, 160)
    assert final_image.mode == "RGB"

    output_dir = tmp_path / "输出"
    for fmt, extension in (("PNG", ".png"), ("JPG", ".jpg")):
        target = build_output_path(source_path, output_dir, 1, fmt)
        saved = save_image(
            final_image, target, fmt, quality=90, compress_level=6
        )
        assert saved == target
        assert target.name == f"测试照片_001{extension}"
        assert target.is_file()
        with Image.open(target) as exported:
            assert exported.size == (213, 160)

    assert hashlib.sha256(source_path.read_bytes()).hexdigest() == original_hash
