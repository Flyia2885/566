"""SQLite 数据层测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from glowline.data import (
    add_history,
    clear_history,
    delete_preset,
    get_preset,
    list_history,
    list_presets,
    load_preset_modules,
    save_preset,
)


def test_preset_roundtrip_and_modules_only(tmp_path: Path):
    db = tmp_path / "store.db"
    modules = {"crop": {"enabled": True, "ratio": "1:1"}, "watermark": {"text": "中文水印"}}
    payload = {"modules": modules, "per_image": {"id1": {"crop": {"ratio": "4:3"}}}}
    pid = save_preset("测试预设", payload, db)

    record = get_preset(pid, db)
    assert record is not None
    assert record["name"] == "测试预设"
    assert "per_image" not in record["params_json"]
    assert load_preset_modules(pid, db) == modules
    assert len(list_presets(db)) == 1
    assert delete_preset(pid, db)
    assert get_preset(pid, db) is None


def test_preset_empty_name_error(tmp_path: Path):
    with pytest.raises(ValueError, match="不能为空"):
        save_preset("   ", {}, tmp_path / "store.db")


def test_history_write_and_list(tmp_path: Path):
    db = tmp_path / "store.db"
    modules = {"collage": {"enabled": True, "mode": "grid"}}
    hid = add_history(10, "collage", modules, tmp_path / "输出", 1, 0, "completed", db)
    add_history(3, "batch", modules, tmp_path / "输出", 2, 1, "cancelled", db)
    rows = list_history(db_path=db)
    assert len(rows) == 2
    assert rows[1]["id"] == hid
    assert rows[1]["image_count"] == 10
    assert rows[1]["task_type"] == "collage"
    assert rows[1]["status"] == "completed"
    assert rows[0]["status"] == "cancelled"
    assert clear_history(db) == 2
    assert list_history(db_path=db) == []


def test_history_invalid_enum(tmp_path: Path):
    with pytest.raises(ValueError, match="任务类型"):
        add_history(1, "bad", {}, "out", 1, 0, "completed", tmp_path / "store.db")
    with pytest.raises(ValueError, match="任务状态"):
        add_history(1, "single", {}, "out", 1, 0, "bad", tmp_path / "store.db")
