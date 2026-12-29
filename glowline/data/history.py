"""历史任务表读写（成员 C 负责；只保存 modules 部分）。"""

from __future__ import annotations

import json
from pathlib import Path

from .database import connect, init_db, now_iso

TASK_TYPES = ("single", "batch", "collage")
STATUSES = ("completed", "cancelled")


def add_history(
    image_count: int,
    task_type: str,
    modules: dict,
    output_dir: str | Path,
    success_count: int,
    failure_count: int,
    status: str,
    db_path: str | Path | None = None,
) -> int:
    """写入一条历史任务，返回自增 id。"""
    if task_type not in TASK_TYPES:
        raise ValueError(f"不支持的任务类型：{task_type!r}")
    if status not in STATUSES:
        raise ValueError(f"不支持的任务状态：{status!r}")
    if not isinstance(modules, dict):
        raise ValueError("历史参数 modules 必须为字典")
    payload = modules.get("modules", modules) if "modules" in modules else modules
    params_json = json.dumps(payload, ensure_ascii=False)
    path = init_db(db_path)
    with connect(path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO history (
                created_at, image_count, task_type, params_json,
                output_dir, success_count, failure_count, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now_iso(),
                int(image_count),
                task_type,
                params_json,
                str(output_dir),
                int(success_count),
                int(failure_count),
                status,
            ),
        )
        return int(cursor.lastrowid)


def list_history(
    limit: int = 50, db_path: str | Path | None = None
) -> list[dict]:
    path = init_db(db_path)
    with connect(path) as conn:
        rows = conn.execute(
            "SELECT * FROM history ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [dict(row) for row in rows]


def clear_history(db_path: str | Path | None = None) -> int:
    path = init_db(db_path)
    with connect(path) as conn:
        cursor = conn.execute("DELETE FROM history")
        return cursor.rowcount
