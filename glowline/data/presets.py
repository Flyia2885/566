"""预设表读写（成员 C 负责；只保存 modules 部分）。"""

from __future__ import annotations

import json
from pathlib import Path

from .database import connect, init_db, now_iso, resolve_db_path


def _dump_modules(modules: dict) -> str:
    if not isinstance(modules, dict):
        raise ValueError("预设参数必须为包含 modules 键的字典或模块字典")
    payload = modules.get("modules", modules) if "modules" in modules else modules
    if not isinstance(payload, dict):
        raise ValueError("预设参数 modules 必须为字典")
    return json.dumps(payload, ensure_ascii=False)


def save_preset(
    name: str,
    modules: dict,
    db_path: str | Path | None = None,
) -> int:
    """保存一条预设，返回自增 id。"""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("预设名称不能为空")
    path = init_db(db_path)
    params_json = _dump_modules(modules)
    with connect(path) as conn:
        cursor = conn.execute(
            "INSERT INTO presets (name, params_json, created_at) VALUES (?, ?, ?)",
            (name.strip(), params_json, now_iso()),
        )
        return int(cursor.lastrowid)


def list_presets(db_path: str | Path | None = None) -> list[dict]:
    path = init_db(db_path)
    with connect(path) as conn:
        rows = conn.execute(
            "SELECT id, name, params_json, created_at FROM presets ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_preset(preset_id: int, db_path: str | Path | None = None) -> dict | None:
    path = init_db(db_path)
    with connect(path) as conn:
        row = conn.execute(
            "SELECT id, name, params_json, created_at FROM presets WHERE id = ?",
            (preset_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def load_preset_modules(
    preset_id: int, db_path: str | Path | None = None
) -> dict | None:
    """读取预设的 modules 字典；调用方负责补齐默认值并清空 per_image。"""
    record = get_preset(preset_id, db_path)
    if record is None:
        return None
    return json.loads(record["params_json"])


def delete_preset(preset_id: int, db_path: str | Path | None = None) -> bool:
    path = resolve_db_path(db_path)
    if not path.exists():
        return False
    with connect(path) as conn:
        cursor = conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
        return cursor.rowcount > 0
