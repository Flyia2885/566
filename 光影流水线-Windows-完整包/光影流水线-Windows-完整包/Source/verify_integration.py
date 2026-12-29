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
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QApplication
from watermarker.ui.main_window import MainWindow


def wait_for_preview(app, window, timeout=8):
    deadline = time.time() + timeout
    app.processEvents()
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.02)
        if (
            window._preview_worker is None
            and window._gallery_worker is None
            and window._preview_full_img is not None
        ):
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

    params = window._collect_preview_params()
    assert params["source_params"][paths[0]]["brightness"] == 110
    assert params["source_params"][paths[1]]["brightness"] == 100
    window.collage_brightness_slider.setValue(112)
    assert window._collect_preview_params()["collage_adjustments"].brightness == 1.12

    window.collage_layout_combo.setCurrentText("自由拖拽")
    window.collage_drag_combo.setCurrentIndex(0)
    window._do_refresh_preview()
    wait_for_preview(app, window)
    layout = window._preview_layout
    assert layout["paths"] == paths
    assert len(layout["rects"]) == 2 and layout["bounds"] is not None

    pixmap = window.preview.pixmap()
    left = (window.preview.width() - pixmap.width()) / 2
    top = (window.preview.height() - pixmap.height()) / 2
    scale_x = pixmap.width() / window._preview_full_img.width
    scale_y = pixmap.height() / window._preview_full_img.height
    x, y, w, h = layout["rects"][-1]

    class FakeDragEvent:
        def __init__(self, image_x, image_y):
            self._position = QPointF(left + image_x * scale_x, top + image_y * scale_y)
            self.accepted = False

        def position(self):
            return self._position

        def button(self):
            return Qt.LeftButton

        def accept(self):
            self.accepted = True

    press = FakeDragEvent(x + w / 2, y + h / 2)
    window._preview_mouse_press(press)
    assert press.accepted and window._dragging_collage_path == paths[-1]
    move = FakeDragEvent(x + w / 2 - 30, y + h / 2 + 30)
    window._preview_mouse_move(move)
    assert paths[-1] in window._collage_free_positions
    assert window._collage_free_positions[paths[-1]][0] < 1.0
    assert window._collage_free_positions[paths[-1]][1] > 0.0
    window._preview_mouse_release(move)
    wait_for_preview(app, window)

    first_item = window.file_list.item(0)
    first_item.setCheckState(Qt.Unchecked)
    window._on_collage_item_clicked(first_item)
    assert window._selected_collage_files() == [paths[1]]
    wait_for_preview(app, window)

    third = root / "sample2.png"
    Image.new("RGB", (300, 200), (30, 150, 90)).save(third)
    window._add_files([str(third)])
    window.file_list.setCurrentRow(1)
    wait_for_preview(app, window)
    window.file_list.clearSelection()
    window.file_list.item(1).setSelected(True)
    window.file_list.item(2).setSelected(True)
    window._remove_selected()
    assert window._files == [paths[0]]
    assert window._img_path == paths[0]
    wait_for_preview(app, window)

window.close()
print("PASS 任意图片勾选、逐图/整体调色隔离、全方向拖拽与批量移除")
