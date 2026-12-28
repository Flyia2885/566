"""Windows 主窗口烟雾测试：控件、默认值和参数快照。"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from PySide6.QtWidgets import QApplication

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

    def test_collage_parameters_are_snapshotted(self):
        self.window.collage_enabled.setChecked(True)
        self.window.collage_layout_combo.setCurrentText("网格")
        self.window.collage_border_spin.setValue(30)
        params = self.window._collect_params_dict()
        self.assertTrue(params["collage_enabled"])
        self.assertEqual(params["collage_layout"], "网格")
        self.assertEqual(params["collage_border"], 30)


if __name__ == "__main__":
    unittest.main()
