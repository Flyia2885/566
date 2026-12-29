"""Windows 本地验证：核心水印、资源文件和 Qt 主窗口。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image
from watermarker.core.watermark import TextWatermark, add_text_watermark
from watermarker.resources import resource_path

font_path = resource_path("assets", "fonts", "MiSans-Regular.ttf")
image = Image.new("RGB", (800, 600), (0, 0, 0))
result = add_text_watermark(
    image,
    TextWatermark(text="测试 WATERMARK", font_path=str(font_path), position="右下"),
)
assert result.size == image.size
assert result.convert("RGB").getbbox() is not None
print("PASS Windows 内置字体文字水印")

for relative in (
    ("ui", "theme.qss"),
    ("ui", "theme_light.qss"),
    ("assets", "icons", "alpha-orange.png"),
):
    assert resource_path(*relative).is_file(), relative
print("PASS 界面资源文件")

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from watermarker.ui.main_window import MainWindow

app = QApplication([])
window = MainWindow()
window.show()
QTimer.singleShot(1500, app.quit)
exit_code = app.exec()
assert exit_code == 0, exit_code
print("PASS Qt 主窗口启动与关闭")
