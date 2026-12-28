"""批量处理执行器（成员 A 负责，Day 3 实现；Day 1 仅保留接口骨架）。"""

from __future__ import annotations

import threading
from typing import Callable

from .models import BatchResult, ProgressInfo, SourceImage


def run_batch(
    sources: list[SourceImage],
    params: dict,
    progress_cb: Callable[[ProgressInfo], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> BatchResult:
    """批量统一入口：加载、按固定顺序执行处理模块并导出。

    契约要点：
    - 启动前校验空列表、参数范围与拼接容量，失败抛中文 ValueError；
    - 按契约固定执行序动态组装模块，支持逐图参数覆盖；
    - 单张图片读取/处理/保存失败记入 results 并继续后续图片；
    - 进度按源图片张数计，取消后停止后续图片、不回滚已导出结果；
    - 同步函数，由 B 放入后台线程调用；core 不 import PySide6。
    """
    raise NotImplementedError("Day 3 待实现：run_batch 执行器")
