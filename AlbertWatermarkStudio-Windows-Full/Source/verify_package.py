"""验证 PyInstaller 产物能启动，并在检查后关闭测试进程。"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parent
exe = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "dist" / "AlbertWatermarkStudio" / "AlbertWatermarkStudio.exe"
assert exe.is_file(), f"缺少程序：{exe}"

env = os.environ.copy()
env["QT_QPA_PLATFORM"] = "offscreen"
process = subprocess.Popen([str(exe)], cwd=exe.parent, env=env)
try:
    time.sleep(8)
    code = process.poll()
    assert code is None, f"程序提前退出，退出码：{code}"
    print(f"PASS 打包程序持续运行，PID={process.pid}")
finally:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
print("PASS 打包程序测试进程已关闭")
