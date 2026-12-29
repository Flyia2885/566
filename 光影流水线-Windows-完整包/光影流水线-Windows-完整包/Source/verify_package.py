"""正常 Windows 模式下验证打包程序，并确认主窗口真实可见。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parent
exe = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "dist" / "LightPipeline" / "LightPipeline.exe"
assert exe.is_file(), f"缺少程序：{exe}"

user32 = ctypes.windll.user32
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def process_windows(pid: int):
    """返回该进程的顶层窗口：(句柄, 是否可见, 标题)。"""
    found = []

    def callback(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        found.append((int(hwnd), bool(user32.IsWindowVisible(hwnd)), buffer.value))
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return found


env = os.environ.copy()
# 不使用 offscreen：必须覆盖用户双击 EXE 时的真实 Windows 窗口路径。
env.pop("QT_QPA_PLATFORM", None)
env.pop("QT_PLUGIN_PATH", None)
process = subprocess.Popen([str(exe)], cwd=exe.parent, env=env)
last_windows = []
try:
    deadline = time.time() + 20
    main_window = None
    while time.time() < deadline:
        code = process.poll()
        assert code is None, f"程序提前退出，退出码：{code}"
        last_windows = process_windows(process.pid)
        visible = [item for item in last_windows if item[1] and item[2] == "光影流水线"]
        if visible:
            main_window = visible[0]
            break
        time.sleep(0.5)
    assert main_window is not None, f"20 秒内未检测到可见主窗口，窗口列表：{last_windows}"
    print(f"PASS 主窗口真实可见，PID={process.pid}，标题={main_window[2]}，句柄={main_window[0]}")
finally:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
print("PASS 打包程序测试进程已关闭")
