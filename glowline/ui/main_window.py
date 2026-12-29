"""光影流水线 - 主窗口（成员 B 负责）。

依据学校 AI 工具使用规范：如参考 AI 辅助生成的样板代码，须在实习报告中
声明使用的内容与范围并逐处标注。
"""

import json
import sys
import uuid
from pathlib import Path

from PIL import Image, ImageOps

from glowline.core import constants as core_constants
from glowline.core.models import ImageItem, ModuleContext
from glowline.core.modules import adjust, collage, crop, watermark
from glowline.data import (
    add_history,
    clear_history,
    list_history,
    list_presets,
    load_preset_modules,
    save_preset,
)
from PySide6.QtCore import QEvent, QSize, QTimer, Qt
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

# UI 层只读引用 core 公共常量，不在界面层另定义一份（契约 11.1）
IMAGE_EXTS = set(core_constants.SUPPORTED_FORMATS.keys())
CROP_RATIO_CHOICES = tuple(core_constants.CROP_RATIOS.keys())
COLLAGE_MODE_CHOICES = core_constants.COLLAGE_MODES
WATERMARK_TYPE_CHOICES = core_constants.WATERMARK_TYPES
EXPORT_FORMAT_CHOICES = tuple(core_constants.EXPORT_FORMATS.keys())
IMAGE_FILTER = "图片文件 (" + " ".join(
    "*" + ext for ext in sorted(IMAGE_EXTS)
) + ")"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("光影流水线")
        self.resize(1200, 760)
        self.setAcceptDrops(True)

        # 参数变化后延迟刷新预览，避免连续拖动滑杆时重复重算
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(80)
        self._preview_timer.timeout.connect(self._refresh_preview)

        central = QWidget()
        self.setCentralWidget(central)

        splitter = QSplitter(Qt.Horizontal)
        central_layout = QHBoxLayout(central)
        central_layout.setContentsMargins(8, 8, 8, 8)
        central_layout.addWidget(splitter)

        splitter.addWidget(self._build_file_panel())
        splitter.addWidget(self._build_preview_panel())
        splitter.addWidget(self._build_param_panel())

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        splitter.setStretchFactor(2, 2)

        self.btn_import.clicked.connect(self.on_import_clicked)
        self.btn_remove.clicked.connect(self.remove_selected)
        self.btn_clear.clicked.connect(self.on_clear_clicked)
        self.file_list.currentItemChanged.connect(self.on_selection_changed)

        self._preview_pixmap = None
        self._updating_preview = False
        self.preview_label.installEventFilter(self)
        self._per_image = {}
        self._wm_image_path = None
        self._export_dir = None
        self._mode_edit = False
        self._preview_zoom = 1.0
        self._dragging_watermark = False
        self._connect_preview_signals()

    def _connect_preview_signals(self):
        """右栏任意参数变化都触发预览刷新（防抖）。"""
        boxes = [
            self.gb_adjust_before, self.gb_crop, self.gb_collage,
            self.gb_adjust_after, self.gb_watermark,
        ]
        for box in boxes:
            box.toggled.connect(self._schedule_preview)

        spins = [
            self.sp_brightness_before, self.sp_contrast_before, self.sp_saturation_before,
            self.sp_collage_rows, self.sp_collage_cols, self.sp_collage_border,
            self.sp_collage_gap, self.sp_collage_radius,
            self.sp_brightness_after, self.sp_contrast_after, self.sp_saturation_after,
            self.sp_wm_size_ratio, self.sp_wm_opacity, self.sp_wm_rx, self.sp_wm_ry,
            self.sp_export_quality, self.sp_export_compress,
        ]
        for spin in spins:
            spin.valueChanged.connect(self._schedule_preview)

        combos = [
            self.cb_crop_ratio, self.cb_collage_mode, self.cb_wm_type,
            self.cb_export_format,
        ]
        for combo in combos:
            combo.currentTextChanged.connect(self._schedule_preview)

        self.le_wm_text.textChanged.connect(self._schedule_preview)
        self.btn_wm_image.clicked.connect(self._schedule_preview)
        self.file_list.itemChanged.connect(self._schedule_preview)
        self.gb_watermark.toggled.connect(self._update_cursor)

    def _schedule_preview(self):
        self._preview_timer.start()

    def _build_file_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(220)
        layout = QVBoxLayout(panel)

        button_row = QHBoxLayout()
        self.btn_import = QPushButton("导入")
        self.btn_remove = QPushButton("删除")
        self.btn_clear = QPushButton("清空")
        button_row.addWidget(self.btn_import)
        button_row.addWidget(self.btn_remove)
        button_row.addWidget(self.btn_clear)
        layout.addLayout(button_row)

        self.file_list = QListWidget()
        self.file_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        layout.addWidget(self.file_list, 1)
        return panel

    def _build_preview_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(320)
        layout = QVBoxLayout(panel)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("预览区"))
        top_row.addStretch(1)
        self.btn_mode = QPushButton("模式：浏览（滚轮换图）")
        self.btn_mode.setCheckable(True)
        self.btn_mode.clicked.connect(self._on_mode_toggled)
        top_row.addWidget(self.btn_mode)
        layout.addLayout(top_row)

        self.preview_scroll = QScrollArea()
        self.preview_scroll.setWidgetResizable(False)
        self.preview_scroll.setAlignment(Qt.AlignCenter)
        self.preview_scroll.setStyleSheet(
            "background-color: #f0f0f0; border: 1px solid #d0d0d0;"
        )
        self.preview_label = QLabel("暂无图片")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setScaledContents(False)
        self.preview_scroll.setWidget(self.preview_label)
        layout.addWidget(self.preview_scroll, 1)
        self.preview_scroll.viewport().installEventFilter(self)
        self.preview_label.installEventFilter(self)
        return panel

    def _on_mode_toggled(self, checked: bool):
        self._mode_edit = checked
        self.btn_mode.setText(
            "模式：编辑（滚轮缩放 / 拖动水印）"
            if checked
            else "模式：浏览（滚轮换图）"
        )
        if not checked:
            self._preview_zoom = 1.0
            self._dragging_watermark = False
        self._update_cursor()
        self._update_preview_scaled()

    def _update_cursor(self):
        editable = self._mode_edit and self.gb_watermark.isChecked()
        self.preview_label.setCursor(
            Qt.OpenHandCursor if editable else Qt.ArrowCursor
        )

    def _build_param_panel(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setMinimumWidth(280)
        scroll.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)

        # 按《接口契约文档》第 3 节固定顺序排列，界面不允许调整顺序
        layout.addWidget(self._build_adjust_group("调色（拼接前）", "before"))
        layout.addWidget(self._build_crop_group())
        layout.addWidget(self._build_collage_group())
        layout.addWidget(self._build_adjust_group("调色（拼接后）", "after"))
        layout.addWidget(self._build_watermark_group())
        layout.addWidget(self._build_export_group())
        layout.addWidget(self._build_preset_group())

        layout.addStretch(1)
        scroll.setWidget(content)
        return scroll

    @staticmethod
    def _double_spin(minimum, maximum, value, decimals=2, step=0.05) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(decimals)
        spin.setSingleStep(step)
        spin.setValue(value)
        return spin

    @staticmethod
    def _int_spin(minimum, maximum, value) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        return spin

    @staticmethod
    def _apply_color_button(btn: QPushButton, rgb: list[int]) -> None:
        btn.setStyleSheet(
            f"background-color: rgb({rgb[0]}, {rgb[1]}, {rgb[2]});"
        )

    def _make_color_button(self, rgb: tuple[int, int, int], attr: str) -> QPushButton:
        setattr(self, attr, list(rgb))
        btn = QPushButton()
        btn.setFixedWidth(36)
        self._apply_color_button(btn, getattr(self, attr))

        def choose():
            current = QColor(*getattr(self, attr))
            color = QColorDialog.getColor(current, self, "选择颜色")
            if color.isValid():
                value = [color.red(), color.green(), color.blue()]
                setattr(self, attr, value)
                self._apply_color_button(btn, value)
                self._schedule_preview()

        btn.clicked.connect(choose)
        return btn

    def _make_toggle_group(self, title: str) -> tuple[QGroupBox, QFormLayout]:
        """可勾选分组：未勾选时隐藏内容区，勾选后才显示参数控件。"""
        box = QGroupBox(title)
        box.setCheckable(True)
        box.setChecked(False)
        body = QWidget()
        form = QFormLayout(body)
        form.setContentsMargins(4, 4, 4, 4)
        outer = QVBoxLayout(box)
        outer.addWidget(body)
        box.toggled.connect(body.setVisible)
        body.setVisible(False)
        return box, form

    def _build_adjust_group(self, title: str, suffix: str) -> QGroupBox:
        box, form = self._make_toggle_group(title)

        brightness = self._double_spin(0.0, 2.0, 1.0)
        contrast = self._double_spin(0.0, 2.0, 1.0)
        saturation = self._double_spin(0.0, 2.0, 1.0)
        form.addRow("亮度", brightness)
        form.addRow("对比度", contrast)
        form.addRow("饱和度", saturation)

        if suffix == "before":
            self.gb_adjust_before = box
            self.sp_brightness_before = brightness
            self.sp_contrast_before = contrast
            self.sp_saturation_before = saturation
        else:
            self.gb_adjust_after = box
            self.sp_brightness_after = brightness
            self.sp_contrast_after = contrast
            self.sp_saturation_after = saturation
            hint = QLabel("未启用拼接时仍按 N→N 逐张执行")
            hint.setWordWrap(True)
            form.addRow(hint)
        return box

    def _build_crop_group(self) -> QGroupBox:
        box, form = self._make_toggle_group("裁剪")

        self.gb_crop = box
        self.cb_crop_ratio = QComboBox()
        self.cb_crop_ratio.addItems(CROP_RATIO_CHOICES)
        form.addRow("比例", self.cb_crop_ratio)
        return box

    def _build_collage_group(self) -> QGroupBox:
        box, form = self._make_toggle_group("拼接")

        self.gb_collage = box
        self.cb_collage_mode = QComboBox()
        self.cb_collage_mode.addItems(COLLAGE_MODE_CHOICES)
        self.sp_collage_rows = self._int_spin(1, 10, 2)
        self.sp_collage_cols = self._int_spin(1, 10, 2)
        self.sp_collage_border = self._int_spin(0, 500, 0)
        self.sp_collage_gap = self._int_spin(0, 500, 0)
        self.sp_collage_radius = self._int_spin(0, 500, 0)
        self.btn_collage_bg = self._make_color_button(
            (255, 255, 255), "_collage_background"
        )

        form.addRow("模式", self.cb_collage_mode)
        form.addRow("行数", self.sp_collage_rows)
        form.addRow("列数", self.sp_collage_cols)
        form.addRow("边框宽度", self.sp_collage_border)
        form.addRow("间距", self.sp_collage_gap)
        form.addRow("圆角", self.sp_collage_radius)
        form.addRow("背景色", self.btn_collage_bg)
        return box

    def _build_watermark_group(self) -> QGroupBox:
        box, form = self._make_toggle_group("水印")

        self.gb_watermark = box
        self.cb_wm_type = QComboBox()
        self.cb_wm_type.addItems(WATERMARK_TYPE_CHOICES)
        self.le_wm_text = QLineEdit()
        self.btn_wm_image = QPushButton("选择图片水印")
        self.lbl_wm_image = QLabel("未选择")
        self.sp_wm_size_ratio = self._double_spin(0.01, 0.50, 0.06, decimals=3, step=0.01)
        self.btn_wm_color = self._make_color_button((255, 255, 255), "_wm_color")
        self.sp_wm_opacity = self._double_spin(0.0, 1.0, 0.8)
        self.sp_wm_rx = self._double_spin(0.0, 1.0, 0.5, decimals=3)
        self.sp_wm_ry = self._double_spin(0.0, 1.0, 0.5, decimals=3)

        self.btn_wm_image.clicked.connect(self._choose_watermark_image)

        form.addRow("类型", self.cb_wm_type)
        form.addRow("文字", self.le_wm_text)
        form.addRow("图片", self.btn_wm_image)
        form.addRow("图片路径", self.lbl_wm_image)
        form.addRow("尺寸比例", self.sp_wm_size_ratio)
        form.addRow("颜色", self.btn_wm_color)
        form.addRow("透明度", self.sp_wm_opacity)
        form.addRow("相对 X", self.sp_wm_rx)
        form.addRow("相对 Y", self.sp_wm_ry)
        return box

    def _build_export_group(self) -> QGroupBox:
        box = QGroupBox("导出")
        box.setCheckable(False)
        form = QFormLayout(box)

        self.cb_export_format = QComboBox()
        self.cb_export_format.addItems(EXPORT_FORMAT_CHOICES)
        self.sp_export_quality = self._int_spin(1, 100, 90)
        self.sp_export_compress = self._int_spin(0, 9, 6)
        self.btn_export_dir = QPushButton("选择输出目录")
        self.lbl_export_dir = QLabel("默认：原图同级 output")
        self.btn_export_dir.clicked.connect(self._choose_export_dir)

        form.addRow("格式", self.cb_export_format)
        form.addRow("JPG 质量", self.sp_export_quality)
        form.addRow("PNG 压缩级别", self.sp_export_compress)
        form.addRow("输出目录", self.btn_export_dir)
        form.addRow("目录路径", self.lbl_export_dir)
        return box

    def _build_preset_group(self) -> QGroupBox:
        box = QGroupBox("预设与历史")
        row = QHBoxLayout(box)
        self.btn_save_preset = QPushButton("保存预设")
        self.btn_load_preset = QPushButton("加载预设")
        self.btn_view_history = QPushButton("查看历史")
        row.addWidget(self.btn_save_preset)
        row.addWidget(self.btn_load_preset)
        row.addWidget(self.btn_view_history)
        self.btn_save_preset.clicked.connect(self._on_save_preset)
        self.btn_load_preset.clicked.connect(self._on_load_preset)
        self.btn_view_history.clicked.connect(self._on_view_history)
        return box

    def _on_save_preset(self):
        name, ok = QInputDialog.getText(self, "保存预设", "预设名称：")
        if ok and name.strip():
            try:
                save_preset(name.strip(), self.collect_params()["modules"])
                QMessageBox.information(self, "提示", f"已保存预设「{name.strip()}」")
            except Exception as exc:
                QMessageBox.warning(self, "保存失败", str(exc))

    def _on_load_preset(self):
        presets = list_presets()
        if not presets:
            QMessageBox.information(self, "提示", "暂无已保存的预设")
            return
        name, ok = QInputDialog.getItem(
            self, "加载预设", "选择预设：", [p["name"] for p in presets], 0, False
        )
        if not ok:
            return
        record = next(p for p in presets if p["name"] == name)
        self._apply_modules(json.loads(record["params_json"]))
        QMessageBox.information(self, "提示", f"已加载预设「{name}」，逐图覆盖已清空")

    def _apply_modules(self, modules: dict):
        """从预设恢复全局参数，缺失字段补默认值，per_image 置空（契约 5.4）。"""
        self._per_image = {}
        def val(key, field, default):
            return modules.get(key, {}).get(field, default)

        self.gb_adjust_before.setChecked(bool(val("adjust_before", "enabled", False)))
        self.sp_brightness_before.setValue(float(val("adjust_before", "brightness", 1.0)))
        self.sp_contrast_before.setValue(float(val("adjust_before", "contrast", 1.0)))
        self.sp_saturation_before.setValue(float(val("adjust_before", "saturation", 1.0)))
        self.gb_crop.setChecked(bool(val("crop", "enabled", False)))
        self.cb_crop_ratio.setCurrentText(str(val("crop", "ratio", "original")))
        collage_mod = modules.get("collage", {})
        self.gb_collage.setChecked(bool(collage_mod.get("enabled", False)))
        self.cb_collage_mode.setCurrentText(str(collage_mod.get("mode", "grid")))
        self.sp_collage_rows.setValue(int(collage_mod.get("rows", 2)))
        self.sp_collage_cols.setValue(int(collage_mod.get("cols", 2)))
        self.sp_collage_border.setValue(int(collage_mod.get("border", 0)))
        self.sp_collage_gap.setValue(int(collage_mod.get("gap", 0)))
        self.sp_collage_radius.setValue(int(collage_mod.get("radius", 0)))
        self._collage_background = list(collage_mod.get("background", [255, 255, 255]))
        self._apply_color_button(self.btn_collage_bg, self._collage_background)
        self.gb_adjust_after.setChecked(bool(val("adjust_after", "enabled", False)))
        self.sp_brightness_after.setValue(float(val("adjust_after", "brightness", 1.0)))
        self.sp_contrast_after.setValue(float(val("adjust_after", "contrast", 1.0)))
        self.sp_saturation_after.setValue(float(val("adjust_after", "saturation", 1.0)))
        wm = modules.get("watermark", {})
        self.gb_watermark.setChecked(bool(wm.get("enabled", False)))
        self.cb_wm_type.setCurrentText(str(wm.get("type", "text")))
        self.le_wm_text.setText(str(wm.get("text", "")))
        self._wm_image_path = wm.get("image_path")
        self.lbl_wm_image.setText(Path(self._wm_image_path).name if self._wm_image_path else "未选择")
        self.sp_wm_size_ratio.setValue(float(wm.get("size_ratio", 0.06)))
        self._wm_color = list(wm.get("color", [255, 255, 255]))
        self._apply_color_button(self.btn_wm_color, self._wm_color)
        self.sp_wm_opacity.setValue(float(wm.get("opacity", 0.8)))
        self.sp_wm_rx.setValue(float(wm.get("rx", 0.5)))
        self.sp_wm_ry.setValue(float(wm.get("ry", 0.5)))
        export = modules.get("export", {})
        self.cb_export_format.setCurrentText(str(export.get("format", "JPG")))
        self.sp_export_quality.setValue(int(export.get("quality", 90)))
        self.sp_export_compress.setValue(int(export.get("compress_level", 6)))
        self._export_dir = export.get("output_dir")
        self.lbl_export_dir.setText(Path(self._export_dir).name if self._export_dir else "默认：原图同级 output")

    def _on_view_history(self):
        rows = list_history(limit=10)
        if not rows:
            QMessageBox.information(self, "提示", "暂无历史任务")
            return
        lines = [
            f"{r['created_at']} | {r['task_type']} | {r['image_count']} 张 | "
            f"成功 {r['success_count']} / 失败 {r['failure_count']} | {r['status']}"
            for r in rows
        ]
        QMessageBox.information(self, "历史任务（最近 10 条）", "\n".join(lines))

    def _choose_watermark_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择水印图片", "", "图片文件 (*.png *.jpg *.jpeg)"
        )
        if path:
            self._wm_image_path = str(Path(path).resolve())
            self.lbl_wm_image.setText(Path(path).name)
            self._schedule_preview()

    def _choose_export_dir(self):
        path = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if path:
            self._export_dir = str(Path(path).resolve())
            self.lbl_export_dir.setText(Path(path).name)

    def collect_params(self) -> dict:
        """按《接口契约文档》5.1 返回运行时参数结构。"""
        params = {
            "modules": {
                "adjust_before": {
                    "enabled": self.gb_adjust_before.isChecked(),
                    "brightness": self.sp_brightness_before.value(),
                    "contrast": self.sp_contrast_before.value(),
                    "saturation": self.sp_saturation_before.value(),
                },
                "crop": {
                    "enabled": self.gb_crop.isChecked(),
                    "ratio": self.cb_crop_ratio.currentText(),
                },
                "collage": {
                    "enabled": self.gb_collage.isChecked(),
                    "mode": self.cb_collage_mode.currentText(),
                    "rows": self.sp_collage_rows.value(),
                    "cols": self.sp_collage_cols.value(),
                    "border": self.sp_collage_border.value(),
                    "gap": self.sp_collage_gap.value(),
                    "radius": self.sp_collage_radius.value(),
                    "background": list(self._collage_background),
                },
                "adjust_after": {
                    "enabled": self.gb_adjust_after.isChecked(),
                    "brightness": self.sp_brightness_after.value(),
                    "contrast": self.sp_contrast_after.value(),
                    "saturation": self.sp_saturation_after.value(),
                },
                "watermark": {
                    "enabled": self.gb_watermark.isChecked(),
                    "type": self.cb_wm_type.currentText(),
                    "text": self.le_wm_text.text(),
                    "image_path": self._wm_image_path,
                    "size_ratio": self.sp_wm_size_ratio.value(),
                    "color": list(self._wm_color),
                    "opacity": self.sp_wm_opacity.value(),
                    "rx": self.sp_wm_rx.value(),
                    "ry": self.sp_wm_ry.value(),
                },
                "export": {
                    "format": self.cb_export_format.currentText(),
                    "quality": self.sp_export_quality.value(),
                    "compress_level": self.sp_export_compress.value(),
                    "output_dir": self._export_dir,
                },
            },
            "per_image": dict(self._per_image),
        }
        # 未勾选的图片用逐图覆盖把调色参数置为 1.0（等效原图），
        # 符合契约 5.3 的字段级合并与「enabled 仅全局」约定
        checked_ids = self._checked_item_ids()
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            item_id = item.data(Qt.UserRole + 1)
            if item_id not in checked_ids:
                params["per_image"].setdefault(item_id, {})["adjust_before"] = {
                    "brightness": core_constants.DEFAULT_ADJUST,
                    "contrast": core_constants.DEFAULT_ADJUST,
                    "saturation": core_constants.DEFAULT_ADJUST,
                }
        return params

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls()]
        self.add_files(paths)
        event.acceptProposedAction()

    def on_import_clicked(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "选择图片", "", IMAGE_FILTER)
        self.add_files(paths)

    def add_files(self, paths):
        existing = {
            self.file_list.item(i).data(Qt.UserRole)
            for i in range(self.file_list.count())
        }
        for raw in paths:
            path = Path(raw)
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS:
                continue
            key = str(path.resolve())
            if key in existing:
                continue
            existing.add(key)
            item = QListWidgetItem(path.name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            item.setData(Qt.UserRole, key)
            # item_id 在导入时生成，稳定不随排序/删除变化（契约 4.1、5.3）
            item.setData(Qt.UserRole + 1, uuid.uuid4().hex)
            self.file_list.addItem(item)
        if self.file_list.currentRow() < 0 and self.file_list.count() > 0:
            self.file_list.setCurrentRow(0)

    def checked_sources(self):
        """返回当前勾选参与处理的列表项（用于逐图调色与拼接子集）。"""
        return [
            self.file_list.item(i)
            for i in range(self.file_list.count())
            if self.file_list.item(i).checkState() == Qt.Checked
        ]

    def _checked_item_ids(self) -> set[str]:
        return {item.data(Qt.UserRole + 1) for item in self.checked_sources()}

    def remove_selected(self):
        rows = sorted(
            {self.file_list.row(item) for item in self.file_list.selectedItems()},
            reverse=True,
        )
        for row in rows:
            self.file_list.takeItem(row)

    def on_clear_clicked(self):
        self.file_list.clear()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_preview()

    def eventFilter(self, obj, event):
        if obj is self.preview_scroll.viewport():
            if event.type() == QEvent.Resize and not self._updating_preview:
                self._updating_preview = True
                try:
                    self._update_preview_scaled()
                finally:
                    self._updating_preview = False
            elif event.type() == QEvent.Wheel:
                self._on_preview_wheel(event)
                return True
        elif obj is self.preview_label:
            if self._on_watermark_mouse(event):
                return True
        return super().eventFilter(obj, event)

    def _on_watermark_mouse(self, event) -> bool:
        """编辑模式下在预览图上按住并拖动，定位水印中心 (rx, ry)。"""
        if not self._mode_edit or not self.gb_watermark.isChecked():
            return False
        etype = event.type()
        if etype == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            self._dragging_watermark = True
            self._update_watermark_from_mouse(event.position())
            return True
        if etype == QEvent.MouseMove and self._dragging_watermark:
            self._update_watermark_from_mouse(event.position())
            return True
        if etype == QEvent.MouseButtonRelease and self._dragging_watermark:
            self._dragging_watermark = False
            self._refresh_preview()
            return True
        return False

    def _update_watermark_from_mouse(self, pos):
        """把预览控件坐标换算成相对比例，边界与绘制交由 A 的 compute_watermark_box。"""
        pixmap = self._preview_pixmap
        if pixmap is None or pixmap.isNull():
            return
        label_size = self.preview_label.size()
        drawn = pixmap.size().scaled(label_size, Qt.KeepAspectRatio)
        if drawn.width() < 1 or drawn.height() < 1:
            return
        offset_x = (label_size.width() - drawn.width()) / 2
        offset_y = (label_size.height() - drawn.height()) / 2
        rx = max(0.0, min(1.0, (pos.x() - offset_x) / drawn.width()))
        ry = max(0.0, min(1.0, (pos.y() - offset_y) / drawn.height()))
        self.sp_wm_rx.setValue(round(rx, 3))
        self.sp_wm_ry.setValue(round(ry, 3))

    def _on_preview_wheel(self, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return
        if self._mode_edit:
            factor = 1.1 if delta > 0 else 1.0 / 1.1
            self._preview_zoom = max(0.25, min(4.0, self._preview_zoom * factor))
            self._update_preview_scaled()
        else:
            count = self.file_list.count()
            if count == 0:
                return
            row = self.file_list.currentRow()
            target = max(0, row - 1) if delta > 0 else min(count - 1, row + 1)
            if target != row:
                self.file_list.setCurrentRow(target)
        event.accept()

    def on_selection_changed(self, current, previous):
        self._refresh_preview()

    @staticmethod
    def _load_items(widget_items) -> list[ImageItem]:
        items = []
        for seq, widget_item in enumerate(widget_items, start=1):
            path = Path(widget_item.data(Qt.UserRole))
            with Image.open(path) as raw:
                img = ImageOps.exif_transpose(raw)
                img.load()
            items.append(
                ImageItem(
                    item_id=widget_item.data(Qt.UserRole + 1),
                    image=img,
                    source_path=path,
                    origin_stem=path.stem,
                    seq=seq,
                )
            )
        return items

    @staticmethod
    def _apply_module(module, items, key, modules, per_image) -> list[ImageItem]:
        if not modules[key].get("enabled", False):
            return items
        output = []
        for it in items:
            merged = {**modules[key], **per_image.get(it.item_id, {}).get(key, {})}
            ctx = ModuleContext(params_for=lambda _id, mb=merged: mb)
            output.append(module.run([it], merged, ctx)[0])
        return output

    def _refresh_preview(self):
        use_collage = self.collect_params()["modules"]["collage"].get("enabled", False)
        if use_collage:
            source_items = self.checked_sources()
            if not source_items:
                self._preview_pixmap = None
                self.preview_label.setText("请勾选至少一张图片")
                return
        else:
            current_item = self.file_list.currentItem()
            if current_item is None:
                self._preview_pixmap = None
                self.preview_label.setText("暂无图片")
                return
            source_items = [current_item]

        try:
            all_params = self.collect_params()
            modules = all_params["modules"]
            per_image = all_params["per_image"]

            items = self._load_items(source_items)
            # 预览与导出共用 core 模块，固定执行序（契约 3）
            items = self._apply_module(adjust, items, "adjust_before", modules, per_image)
            items = self._apply_module(crop, items, "crop", modules, per_image)
            if use_collage and items:
                items = collage.run(items, modules["collage"], ModuleContext())
            items = self._apply_module(adjust, items, "adjust_after", modules, per_image)
            items = self._apply_module(watermark, items, "watermark", modules, per_image)

            if not items:
                self._preview_pixmap = None
                self.preview_label.setText("没有可预览的结果")
                return
            preview_img = items[0].image
            preview_img.thumbnail((1600, 1600))
            self._preview_pixmap = self._pil_to_qpixmap(preview_img)
        except Exception as exc:
            self._preview_pixmap = None
            self.preview_label.setText(f"预览失败：{exc}")
            return
        self._update_preview_scaled()

    @staticmethod
    def _pil_to_qpixmap(img: Image.Image) -> QPixmap:
        if img.mode == "RGBA":
            qformat = QImage.Format_RGBA8888
            channels = 4
        else:
            img = img.convert("RGB")
            qformat = QImage.Format_RGB888
            channels = 3
        data = img.tobytes()
        qimg = QImage(data, img.width, img.height, img.width * channels, qformat)
        return QPixmap.fromImage(qimg.copy())

    def _update_preview_scaled(self):
        pixmap = self._preview_pixmap
        if pixmap is None or pixmap.isNull():
            return
        size = self.preview_scroll.viewport().size()
        if size.width() < 10 or size.height() < 10:
            return
        fitted = pixmap.size().scaled(size, Qt.KeepAspectRatio)
        target = QSize(
            max(1, int(fitted.width() * self._preview_zoom)),
            max(1, int(fitted.height() * self._preview_zoom)),
        )
        self.preview_label.resize(target)
        self.preview_label.setPixmap(
            pixmap.scaled(target, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
