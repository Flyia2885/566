"""端到端烟雾验证：多图拼接预览、调色参数和自由拖拽坐标。"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
from watermarker.ui.main_window import MainWindow


def wait_for_preview(app, window, timeout=8):
    deadline = time.time() + timeout
    app.processEvents()
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.02)
        if window._preview_worker is None and window._preview_full_img is not None:
            return
    raise TimeoutError("预览渲染超时")


app = QApplication([])
window = MainWindow()
window.show()
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    paths = []
    for index, size in enumerate(((320, 240), (240, 320))):
        path = root / f"sample{index}.png"
        Image.new("RGB", size, (100 + index * 60, 80, 120)).save(path)
        paths.append(str(path))

    window._add_files(paths)
    window._on_template_clicked("tool:collage", "图片拼接")
    window.collage_enabled.setChecked(True)
    window.collage_layout_combo.setCurrentText("横排")
    window.brightness_slider.setValue(110)
    window.contrast_slider.setValue(105)
    window.saturation_slider.setValue(90)
    window.text_enabled.setChecked(True)
    window._do_refresh_preview()
    wait_for_preview(app, window)
    assert window._preview_full_img.width > window._preview_full_img.height

    pixmap = window.preview.pixmap()
    left = (window.preview.width() - pixmap.width()) / 2
    top = (window.preview.height() - pixmap.height()) / 2

    class FakeMouseEvent:
        def position(self):
            return QPointF(left + pixmap.width() * 0.3, top + pixmap.height() * 0.4)

    window._dragging_watermark = "text"
    window._update_free_position_from_mouse(FakeMouseEvent())
    assert abs(window._text_free_position[0] - 0.3) < 1e-9
    assert abs(window._text_free_position[1] - 0.4) < 1e-9
    wait_for_preview(app, window)

window.close()
print("PASS 多图拼接预览、三项调色参数与自由拖拽坐标")
