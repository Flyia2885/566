"""SQLite 连接与建表（成员 C 负责）。

依据学校 AI 工具使用规范：如参考 AI 辅助生成的模块样板，须在实习报告中
声明使用的内容与范围并逐处标注。
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

DEFAULT_DB_PATH = Path.home() / ".glowline" / "store.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS presets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    params_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    image_count INTEGER NOT NULL,
    task_type TEXT NOT NULL,
    params_json TEXT NOT NULL,
    output_dir TEXT NOT NULL,
    success_count INTEGER NOT NULL,
    failure_count INTEGER NOT NULL,
    status TEXT NOT NULL
);
"""


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    return Path(db_path) if db_path is not None else DEFAULT_DB_PATH


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | Path | None = None) -> Path:
    """创建两张表（若不存在），返回数据库文件路径。"""
    path = resolve_db_path(db_path)
    with connect(path) as conn:
        conn.executescript(_SCHEMA)
    return path
