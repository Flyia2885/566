"""Windows 主窗口烟雾测试：控件、默认值和参数快照。"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QAbstractItemView, QApplication, QListWidgetItem

from watermarker.ui.main_window import MainWindow


class MainWindowSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.window = MainWindow()

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.window.deleteLater()
        cls.app.processEvents()

    def test_only_jpg_and_png_export_formats(self):
        formats = [self.window.format_combo.itemText(i) for i in range(self.window.format_combo.count())]
        self.assertEqual(formats, ["JPG", "PNG"])

    def test_bundled_ui_font_is_registered(self):
        from PySide6.QtGui import QFontDatabase
        from watermarker.app import _load_ui_fonts
        _load_ui_fonts()
        self.assertIn("MiSans", QFontDatabase.families())

    def test_original_font_options_and_preset_names_remain(self):
        from watermarker.ui.main_window import FONT_MAP
        self.assertEqual(len(FONT_MAP), 6)
        self.assertIn("冬青黑体 (Hiragino Sans GB)", FONT_MAP)
        self.assertIn("宋体 (Songti)", FONT_MAP)
        for font_path in FONT_MAP.values():
            self.assertTrue(Path(font_path).is_file(), font_path)

    def test_adjustment_defaults(self):
        for key in ("brightness", "contrast", "saturation"):
            self.assertEqual(getattr(self.window, f"{key}_slider").value(), 100)

    def test_template_cards_have_names_and_consistent_preview_height(self):
        card = self.window.template_cards["wm:text"]
        self.assertEqual(card._thumb_label.height(), 118)
        labels = card.findChildren(type(card._thumb_label))
        self.assertTrue(any(label.objectName() == "templateCardName" and label.text() for label in labels))

    def test_application_name_and_three_column_layout(self):
        from watermarker.ui.settings_dialog import APP_NAME
        self.assertEqual(self.window.windowTitle(), "光影流水线")
        self.assertEqual(APP_NAME, "光影流水线")
        self.assertTrue(self.window.preview_panel.isAncestorOf(self.window.preview))
        self.assertTrue(self.window.right_sidebar.isAncestorOf(self.window.gallery_scroll))
        self.assertTrue(self.window.right_sidebar.isAncestorOf(self.window.editor_panel))
        self.assertFalse(self.window.editor_panel.isAncestorOf(self.window.preview))

    def test_preview_zoom_buttons_and_mouse_wheel(self):
        class FakeWheelEvent:
            def __init__(self, delta):
                self.delta = QPoint(0, delta)
                self.accepted = False

            def angleDelta(self):
                return self.delta

            def accept(self):
                self.accepted = True

        self.window._preview_full_img = Image.new("RGB", (400, 240), (30, 60, 90))
        self.window._zoom_fit()
        wheel_in = FakeWheelEvent(120)
        self.window._preview_wheel(wheel_in)
        self.assertTrue(wheel_in.accepted)
        self.assertGreater(self.window._preview_zoom, 1.0)
        self.window._zoom(1.2)
        self.assertEqual(self.window.zoom_label.text(), "132%")
        self.window._zoom_fit()
        self.assertEqual(self.window.zoom_label.text(), "100%")
        self.window._preview_full_img = None
        self.window.preview.clear()

    def test_collage_parameters_are_snapshotted(self):
        self.window.collage_enabled.setChecked(True)
        self.window.collage_layout_combo.setCurrentText("网格")
        self.window.collage_border_spin.setValue(30)
        params = self.window._collect_params_dict()
        self.assertTrue(params["collage_enabled"])
        self.assertEqual(params["collage_layout"], "网格")
        self.assertEqual(params["collage_border"], 30)

    def test_collage_selection_can_choose_any_subset(self):
        window = self.window
        old_files = list(window._files)
        old_states = dict(window._collage_check_states)
        window.file_list.clear()
        window._files = ["a.png", "b.png", "c.png"]
        try:
            for path in window._files:
                item = QListWidgetItem(path)
                item.setData(Qt.UserRole, path)
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked)
                window.file_list.addItem(item)
                window._collage_check_states[path] = Qt.Checked
            window.file_list.item(1).setCheckState(Qt.Unchecked)
            window._on_collage_item_clicked(window.file_list.item(1))
            self.assertEqual(window._selected_collage_files(), ["a.png", "c.png"])
            self.assertEqual(window.collage_selection_label.text(), "已选 2 / 3 张参与拼接")
            window._set_all_collage_selected(False)
            self.assertEqual(window._selected_collage_files(), [])
            window._set_all_collage_selected(True)
            self.assertEqual(window._selected_collage_files(), window._files)
        finally:
            window.file_list.clear()
            window._files = old_files
            window._collage_check_states = old_states
            window._update_collage_selection_label()

    def test_switching_source_does_not_restore_global_collage(self):
        window = self.window
        before = window._collect_params_dict()
        old_positions = dict(window._collage_free_positions)
        try:
            window.collage_enabled.setChecked(True)
            window.collage_layout_combo.setCurrentText("自由拖拽")
            window.collage_border_spin.setValue(47)
            window.collage_brightness_slider.setValue(123)
            window.collage_contrast_slider.setValue(91)
            window.collage_saturation_slider.setValue(107)
            window._collage_free_positions = {"a.png": (0.2, 0.3)}
            incoming = window._collect_params_dict()
            incoming.update({
                "collage_enabled": False,
                "collage_layout": "竖排",
                "collage_border": 5,
                "collage_brightness": 80,
                "collage_contrast": 140,
                "collage_saturation": 60,
                "collage_free_positions": [[0.9, 0.9]],
            })
            window._apply_params_dict(incoming, restore_collage=False)
            self.assertTrue(window.collage_enabled.isChecked())
            self.assertEqual(window.collage_layout_combo.currentText(), "自由拖拽")
            self.assertEqual(window.collage_border_spin.value(), 47)
            self.assertEqual(window.collage_brightness_slider.value(), 123)
            self.assertEqual(window.collage_contrast_slider.value(), 91)
            self.assertEqual(window.collage_saturation_slider.value(), 107)
            self.assertEqual(window._collage_free_positions, {"a.png": (0.2, 0.3)})
        finally:
            window._apply_params_dict(before)
            window._collage_free_positions = old_positions

    def test_remove_selected_supports_noncontiguous_multi_selection(self):
        window = MainWindow()
        paths = ["a.png", "b.png", "c.png", "d.png"]
        try:
            self.assertEqual(window.file_list.selectionMode(), QAbstractItemView.ExtendedSelection)
            window.file_list.blockSignals(True)
            for path in paths:
                item = QListWidgetItem(path)
                item.setData(Qt.UserRole, path)
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked)
                window.file_list.addItem(item)
            window._files = list(paths)
            window._collage_check_states = {path: Qt.Checked for path in paths}
            window._per_image_params = {path: {"brightness": 100 + index} for index, path in enumerate(paths)}
            window._collage_free_positions = {path: (index / 10, 0.0) for index, path in enumerate(paths)}
            window._img_path = "a.png"
            window._last_img_path = "a.png"
            window.file_list.setCurrentRow(0)
            window.file_list.blockSignals(False)
            window.file_list.clearSelection()
            window.file_list.item(1).setSelected(True)
            window.file_list.item(3).setSelected(True)

            window._remove_selected()

            self.assertEqual(window._files, ["a.png", "c.png"])
            self.assertEqual(window.file_list.count(), 2)
            self.assertEqual(set(window._per_image_params), {"a.png", "c.png"})
            self.assertEqual(set(window._collage_free_positions), {"a.png", "c.png"})
            self.assertEqual(set(window._collage_check_states), {"a.png", "c.png"})
            self.assertEqual(window._img_path, "a.png")

            window.file_list.item(0).setSelected(True)
            window.file_list.item(1).setSelected(True)
            window._remove_selected()
            self.assertEqual(window._files, [])
            self.assertEqual(window.file_list.count(), 0)
            self.assertFalse(window.export_btn.isEnabled())
        finally:
            window.close()
            window.deleteLater()

    def test_collage_source_params_are_independent_and_neutral_by_default(self):
        window = self.window
        before = window._collect_params_dict()
        old_path = window._img_path
        old_params = dict(window._per_image_params)
        try:
            window._img_path = "current.png"
            window.brightness_slider.setValue(130)
            window.contrast_slider.setValue(105)
            window.saturation_slider.setValue(95)
            window.crop_combo.setCurrentText("1:1")
            window._per_image_params = {
                "other.png": {"brightness": 80, "contrast": 120, "saturation": 110, "crop": "16:9"}
            }
            sources = window._source_params_for_collage(["current.png", "other.png", "new.png"])
            self.assertEqual(sources["current.png"]["brightness"], 130)
            self.assertEqual(sources["other.png"]["contrast"], 120)
            self.assertEqual(sources["other.png"]["crop"], "16:9")
            self.assertEqual(sources["new.png"], {
                "crop": "不裁剪", "brightness": 100, "contrast": 100, "saturation": 100,
            })
        finally:
            window._apply_params_dict(before, restore_collage=False)
            window._img_path = old_path
            window._per_image_params = old_params


if __name__ == "__main__":
    unittest.main()
