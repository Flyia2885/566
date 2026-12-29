"""core 公共常量（成员 A 维护）。

ui 层只读引用本模块；其他成员需要新增或修改常量时，须先与负责人确认并同步接口契约文档。
"""

from __future__ import annotations

# 输入支持格式：后缀小写 -> Pillow 格式名
SUPPORTED_FORMATS: dict[str, str] = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
}

# 导出格式：契约格式名 -> (文件扩展名, Pillow 格式名)
EXPORT_FORMATS: dict[str, tuple[str, str]] = {
    "JPG": (".jpg", "JPEG"),
    "PNG": (".png", "PNG"),
}
DEFAULT_EXPORT_FORMAT = "JPG"

# 输出目录
DEFAULT_OUTPUT_SUBDIR = "output"

# JPG 导出参数
DEFAULT_JPEG_QUALITY = 90
JPEG_QUALITY_MIN = 1
JPEG_QUALITY_MAX = 100
DEFAULT_JPG_BACKGROUND: tuple[int, int, int] = (255, 255, 255)

# PNG 导出参数（无损压缩级别）
DEFAULT_PNG_COMPRESS_LEVEL = 6
PNG_COMPRESS_MIN = 0
PNG_COMPRESS_MAX = 9

# 调色参数
DEFAULT_ADJUST = 1.0
ADJUST_MIN = 0.0
ADJUST_MAX = 2.0

# 裁剪比例表
CROP_RATIOS: dict[str, tuple[int, int] | None] = {
    "original": None,
    "1:1": (1, 1),
    "4:3": (4, 3),
    "3:4": (3, 4),
    "16:9": (16, 9),
    "9:16": (9, 16),
}
DEFAULT_CROP_RATIO = "original"

# 拼接参数
COLLAGE_MODES = ("grid", "long")
DEFAULT_COLLAGE_MODE = "grid"
DEFAULT_COLLAGE_ROWS = 2
DEFAULT_COLLAGE_COLS = 2
COLLAGE_GRID_MIN = 1
COLLAGE_GRID_MAX = 10
DEFAULT_COLLAGE_BORDER = 0
DEFAULT_COLLAGE_GAP = 0
DEFAULT_COLLAGE_RADIUS = 0
COLLAGE_DRAW_MIN = 0
COLLAGE_DRAW_MAX = 500
DEFAULT_COLLAGE_BACKGROUND: tuple[int, int, int] = (255, 255, 255)

# 水印参数
WATERMARK_FONT_FILENAME = "NotoSansSC-VF.ttf"
WATERMARK_TYPES = ("text", "image")
DEFAULT_WATERMARK_TYPE = "text"
DEFAULT_WATERMARK_SIZE_RATIO = 0.06
WATERMARK_SIZE_RATIO_MIN = 0.01
WATERMARK_SIZE_RATIO_MAX = 0.50
DEFAULT_WATERMARK_COLOR: tuple[int, int, int] = (255, 255, 255)
DEFAULT_WATERMARK_OPACITY = 0.8
WATERMARK_OPACITY_MIN = 0.0
WATERMARK_OPACITY_MAX = 1.0
DEFAULT_WATERMARK_RX = 0.5
DEFAULT_WATERMARK_RY = 0.5
WATERMARK_POSITION_MIN = 0.0
WATERMARK_POSITION_MAX = 1.0
