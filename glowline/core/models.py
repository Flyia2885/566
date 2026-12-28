"""A、B、C 跨模块公共数据结构（成员 A 维护）。

字段定义必须与《光影流水线-完整接口契约文档》第 4.1 节保持一致。
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal

from PIL import Image


@dataclass
class SourceImage:
    """B 传入引擎的一张待处理源图。"""

    item_id: str
    path: Path


@dataclass
class ImageItem:
    """模块之间传递的图片项。"""

    item_id: str
    image: Image.Image
    source_path: Path
    origin_stem: str
    seq: int


@dataclass
class ProgressInfo:
    """进度回调信息：按源图片张数计。"""

    done: int
    total: int
    stage: str


@dataclass
class ItemResult:
    """每个输出结果一条记录。"""

    item_id: str
    source_path: Path
    output_path: Path | None
    success: bool
    error: str | None = None


@dataclass
class BatchResult:
    """一次批量处理的最终结果。"""

    status: Literal["completed", "cancelled"]
    total: int
    success_count: int
    failure_count: int
    results: list[ItemResult]
    effective_output_dir: Path


@dataclass
class ModuleContext:
    """模块执行上下文：提供取消标志与逐图参数解析。"""

    cancel_event: threading.Event | None = None
    params_for: Callable[[str], dict] | None = None
