"""批量处理执行器（成员 A 负责，按《接口契约文档》实现）。

core 层不依赖 UI、数据库；同步执行，由界面层放入后台线程调用。
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from .constants import (
    ADJUST_MAX,
    ADJUST_MIN,
    COLLAGE_DRAW_MAX,
    COLLAGE_DRAW_MIN,
    COLLAGE_GRID_MAX,
    COLLAGE_GRID_MIN,
    COLLAGE_MODES,
    CROP_RATIOS,
    DEFAULT_ADJUST,
    DEFAULT_COLLAGE_BACKGROUND,
    DEFAULT_COLLAGE_BORDER,
    DEFAULT_COLLAGE_COLS,
    DEFAULT_COLLAGE_GAP,
    DEFAULT_COLLAGE_MODE,
    DEFAULT_COLLAGE_RADIUS,
    DEFAULT_COLLAGE_ROWS,
    DEFAULT_CROP_RATIO,
    DEFAULT_EXPORT_FORMAT,
    DEFAULT_JPEG_QUALITY,
    DEFAULT_JPG_BACKGROUND,
    DEFAULT_PNG_COMPRESS_LEVEL,
    DEFAULT_WATERMARK_COLOR,
    DEFAULT_WATERMARK_OPACITY,
    DEFAULT_WATERMARK_RX,
    DEFAULT_WATERMARK_RY,
    DEFAULT_WATERMARK_SIZE_RATIO,
    DEFAULT_WATERMARK_TYPE,
    EXPORT_FORMATS,
    JPEG_QUALITY_MAX,
    JPEG_QUALITY_MIN,
    DEFAULT_OUTPUT_SUBDIR,
    PNG_COMPRESS_MAX,
    PNG_COMPRESS_MIN,
    WATERMARK_OPACITY_MAX,
    WATERMARK_OPACITY_MIN,
    WATERMARK_POSITION_MAX,
    WATERMARK_POSITION_MIN,
    WATERMARK_SIZE_RATIO_MAX,
    WATERMARK_SIZE_RATIO_MIN,
    WATERMARK_TYPES,
)
from .exporter import build_output_path, save_image
from .image_io import load_image
from .models import (
    BatchResult,
    ImageItem,
    ItemResult,
    ModuleContext,
    ProgressInfo,
    SourceImage,
)
from .modules import adjust, collage, crop, watermark

# 允许逐图覆盖的模块与字段（契约 5.3）
_PER_IMAGE_ALLOWED: dict[str, frozenset[str]] = {
    "adjust_before": frozenset({"brightness", "contrast", "saturation"}),
    "crop": frozenset({"ratio"}),
    "watermark": frozenset(
        {
            "type",
            "text",
            "image_path",
            "size_ratio",
            "color",
            "opacity",
            "rx",
            "ry",
        }
    ),
}

_MODULE_DEFAULTS: dict[str, dict] = {
    "adjust_before": {
        "enabled": False,
        "brightness": DEFAULT_ADJUST,
        "contrast": DEFAULT_ADJUST,
        "saturation": DEFAULT_ADJUST,
    },
    "crop": {"enabled": False, "ratio": DEFAULT_CROP_RATIO},
    "collage": {
        "enabled": False,
        "mode": DEFAULT_COLLAGE_MODE,
        "rows": DEFAULT_COLLAGE_ROWS,
        "cols": DEFAULT_COLLAGE_COLS,
        "border": DEFAULT_COLLAGE_BORDER,
        "gap": DEFAULT_COLLAGE_GAP,
        "radius": DEFAULT_COLLAGE_RADIUS,
        "background": list(DEFAULT_COLLAGE_BACKGROUND),
    },
    "adjust_after": {
        "enabled": False,
        "brightness": DEFAULT_ADJUST,
        "contrast": DEFAULT_ADJUST,
        "saturation": DEFAULT_ADJUST,
    },
    "watermark": {
        "enabled": False,
        "type": DEFAULT_WATERMARK_TYPE,
        "text": "",
        "image_path": None,
        "size_ratio": DEFAULT_WATERMARK_SIZE_RATIO,
        "color": list(DEFAULT_WATERMARK_COLOR),
        "opacity": DEFAULT_WATERMARK_OPACITY,
        "rx": DEFAULT_WATERMARK_RX,
        "ry": DEFAULT_WATERMARK_RY,
    },
    "export": {
        "format": DEFAULT_EXPORT_FORMAT,
        "quality": DEFAULT_JPEG_QUALITY,
        "compress_level": DEFAULT_PNG_COMPRESS_LEVEL,
        "output_dir": None,
    },
}


def _check_bool(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} 必须为 true / false，当前为：{value!r}")
    return value


def _check_float(value: object, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} 必须为 {low}-{high} 的数字，当前为：{value!r}")
    result = float(value)
    if not low <= result <= high:
        raise ValueError(f"{name} 必须在 {low}-{high} 之间，当前为：{value!r}")
    return result


def _check_int(value: object, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} 必须为 {low}-{high} 的整数，当前为：{value!r}")
    if not low <= value <= high:
        raise ValueError(f"{name} 必须在 {low}-{high} 之间，当前为：{value!r}")
    return value


def _check_color(value: object, name: str) -> list[int]:
    try:
        channels = tuple(value)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError(f"{name} 必须为 3 个 0-255 的整数 RGB 值") from exc
    if len(channels) != 3 or any(
        not isinstance(c, int) or isinstance(c, bool) or not 0 <= c <= 255
        for c in channels
    ):
        raise ValueError(
            f"{name} 必须为 3 个 0-255 的整数 RGB 值，当前为：{value!r}"
        )
    return list(channels)


def _check_enum(value: object, name: str, allowed: object) -> str:
    if not isinstance(value, str) or value not in allowed:  # type: ignore[operator]
        raise ValueError(f"{name} 取值非法：{value!r}，仅支持 {', '.join(allowed)}")  # type: ignore[arg-type]
    return value


def _check_optional_path(value: object, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ValueError(f"{name} 必须为目录/文件路径或 null，当前为：{value!r}")
    return str(value)


def _validate_block(block: dict, name: str) -> dict:
    """补齐默认值并校验一个模块块的全部字段；返回归一化后的新字典。"""
    if not isinstance(block, dict):
        raise ValueError(f"模块 {name} 参数必须为字典")
    merged = {**_MODULE_DEFAULTS[name], **block}
    if name != "export":
        _check_bool(merged["enabled"], f"模块 {name} 的 enabled")

    if name in ("adjust_before", "adjust_after"):
        for key in ("brightness", "contrast", "saturation"):
            merged[key] = _check_float(
                merged[key], f"{name}.{key}", ADJUST_MIN, ADJUST_MAX
            )
    elif name == "crop":
        merged["ratio"] = _check_enum(merged["ratio"], "裁剪比例 ratio", CROP_RATIOS)
    elif name == "collage":
        merged["mode"] = _check_enum(merged["mode"], "拼接模式 mode", COLLAGE_MODES)
        merged["rows"] = _check_int(
            merged["rows"], "行数 rows", COLLAGE_GRID_MIN, COLLAGE_GRID_MAX
        )
        merged["cols"] = _check_int(
            merged["cols"], "列数 cols", COLLAGE_GRID_MIN, COLLAGE_GRID_MAX
        )
        for key in ("border", "gap", "radius"):
            merged[key] = _check_int(
                merged[key], f"拼接参数 {key}", COLLAGE_DRAW_MIN, COLLAGE_DRAW_MAX
            )
        merged["background"] = _check_color(
            merged["background"], "拼接背景色 background"
        )
    elif name == "watermark":
        merged["type"] = _check_enum(merged["type"], "水印类型 type", WATERMARK_TYPES)
        if not isinstance(merged["text"], str):
            raise ValueError("水印文字 text 必须为字符串")
        merged["image_path"] = _check_optional_path(
            merged["image_path"], "水印图片 image_path"
        )
        merged["size_ratio"] = _check_float(
            merged["size_ratio"],
            "水印大小比例 size_ratio",
            WATERMARK_SIZE_RATIO_MIN,
            WATERMARK_SIZE_RATIO_MAX,
        )
        merged["color"] = _check_color(merged["color"], "水印颜色 color")
        merged["opacity"] = _check_float(
            merged["opacity"], "水印透明度 opacity", WATERMARK_OPACITY_MIN, WATERMARK_OPACITY_MAX
        )
        merged["rx"] = _check_float(
            merged["rx"], "水印横坐标 rx", WATERMARK_POSITION_MIN, WATERMARK_POSITION_MAX
        )
        merged["ry"] = _check_float(
            merged["ry"], "水印纵坐标 ry", WATERMARK_POSITION_MIN, WATERMARK_POSITION_MAX
        )
    elif name == "export":
        merged["format"] = _check_enum(
            merged["format"], "导出格式 format", EXPORT_FORMATS
        )
        merged["quality"] = _check_int(
            merged["quality"], "JPG 质量 quality", JPEG_QUALITY_MIN, JPEG_QUALITY_MAX
        )
        merged["compress_level"] = _check_int(
            merged["compress_level"],
            "PNG 压缩级别 compress_level",
            PNG_COMPRESS_MIN,
            PNG_COMPRESS_MAX,
        )
        merged["output_dir"] = _check_optional_path(
            merged["output_dir"], "输出目录 output_dir"
        )
    return merged


def _normalize_params(params: dict) -> tuple[dict[str, dict], dict[str, dict]]:
    """启动前校验并归一化 modules 与 per_image（契约 5.1–5.3、8.3）。"""
    if not isinstance(params, dict):
        raise ValueError("运行参数 params 必须为字典")
    raw_modules = params.get("modules")
    if not isinstance(raw_modules, dict):
        raise ValueError("运行参数必须包含 modules 字典")
    raw_per_image = params.get("per_image", {})
    if not isinstance(raw_per_image, dict):
        raise ValueError("逐图覆盖参数 per_image 必须为字典")

    modules: dict[str, dict] = {}
    for name, defaults in _MODULE_DEFAULTS.items():
        block = raw_modules.get(name, {})
        if block is None:
            block = {}
        modules[name] = _validate_block(block, name)

    per_image: dict[str, dict] = {}
    for item_id, overrides in raw_per_image.items():
        if not isinstance(item_id, str) or not isinstance(overrides, dict):
            raise ValueError("逐图覆盖参数格式错误：必须按 item_id 映射到字典")
        normalized: dict[str, dict] = {}
        for key, fields in overrides.items():
            if key not in _PER_IMAGE_ALLOWED:
                raise ValueError(f"模块 {key} 不支持逐图覆盖")
            if not isinstance(fields, dict):
                raise ValueError(f"逐图覆盖 {key} 参数必须为字典")
            # 逐图覆盖不得改 enabled，且只允许白名单字段
            allowed = _PER_IMAGE_ALLOWED[key]
            unknown = set(fields) - allowed
            if unknown:
                raise ValueError(
                    f"逐图覆盖 {key} 含不支持的字段：{', '.join(sorted(unknown))}"
                )
            base = {**modules[key], **fields}
            base.pop("enabled", None)
            validated = _validate_block(base, key)
            validated.pop("enabled", None)
            normalized[key] = {
                field: validated[field] for field in allowed if field in fields
            }
        if normalized:
            per_image[item_id] = normalized
    return modules, per_image


def _resolve_output_dir(export_params: dict, sources: list[SourceImage]) -> Path:
    custom = export_params["output_dir"]
    if custom is not None:
        return Path(custom).expanduser()
    return Path(sources[0].path).expanduser().parent / DEFAULT_OUTPUT_SUBDIR


def _cancelled(cancel_event: threading.Event | None) -> bool:
    return cancel_event is not None and cancel_event.is_set()


def _emit(
    progress_cb: Callable[[ProgressInfo], None] | None,
    done: int,
    total: int,
    stage: str,
) -> None:
    if progress_cb is not None:
        progress_cb(ProgressInfo(done=done, total=total, stage=stage))


def _load_as_item(src: SourceImage, seq: int) -> ImageItem:
    path = Path(src.path).expanduser()
    image = load_image(path)
    return ImageItem(
        item_id=src.item_id,
        image=image,
        source_path=path,
        origin_stem=path.stem,
        seq=seq,
    )


def _safe_output_path(
    item: ImageItem,
    output_dir: Path,
    export_params: dict,
    source_paths: set[Path],
) -> Path:
    """生成防覆盖且不指向任意源文件的输出路径（契约 9）。"""
    candidate = build_output_path(
        item.source_path, output_dir, item.seq, export_params["format"]
    )
    suffix_n = 0
    while candidate.resolve() in source_paths:
        suffix_n += 1
        candidate = candidate.with_name(f"{candidate.stem}-{suffix_n}{candidate.suffix}")
    return candidate


def _export_kwargs(export_params: dict) -> dict:
    return {
        "fmt": export_params["format"],
        "quality": export_params["quality"],
        "compress_level": export_params["compress_level"],
        "background": DEFAULT_JPG_BACKGROUND,
    }


def _make_ctx(
    cancel_event: threading.Event | None,
    params_for: Callable[[str], dict] | None,
) -> ModuleContext:
    return ModuleContext(cancel_event=cancel_event, params_for=params_for)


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
    if not sources:
        raise ValueError("没有可处理的图片")
    for src in sources:
        if not isinstance(src, SourceImage) or not isinstance(src.item_id, str):
            raise ValueError("sources 必须为由 SourceImage 组成的列表")

    modules, per_image = _normalize_params(params)
    output_dir = _resolve_output_dir(modules["export"], sources)
    use_collage = modules["collage"]["enabled"]

    if (
        use_collage
        and modules["collage"]["mode"] == "grid"
        and modules["collage"]["rows"] * modules["collage"]["cols"] < len(sources)
    ):
        raise ValueError(
            f"网格容量不足：{modules['collage']['rows']} 行 × "
            f"{modules['collage']['cols']} 列 = "
            f"{modules['collage']['rows'] * modules['collage']['cols']} 格，"
            f"无法容纳 {len(sources)} 张图片"
        )
    if modules["watermark"]["enabled"] and modules["watermark"]["type"] == "image":
        if not modules["watermark"]["image_path"]:
            raise ValueError("图片水印（type='image'）必须提供 image_path")

    source_paths = {Path(src.path).expanduser().resolve() for src in sources}
    total = len(sources)
    results: list[ItemResult] = []
    done = 0
    cancelled = False

    def params_for(item_id: str, key: str) -> dict:
        overrides = per_image.get(item_id, {}).get(key, {})
        return {**modules[key], **overrides}

    pipeline_before = (("adjust_before", adjust), ("crop", crop))
    pipeline_after = (("adjust_after", adjust), ("watermark", watermark))

    if not use_collage:
        for seq, src in enumerate(sources, 1):
            if _cancelled(cancel_event):
                cancelled = True
                break
            current: ImageItem | None = None
            try:
                current = _load_as_item(src, seq)
                for key, module in pipeline_before + pipeline_after:
                    if _cancelled(cancel_event):
                        cancelled = True
                        break
                    if not modules[key]["enabled"]:
                        continue
                    resolver = (
                        (lambda iid, k=key: params_for(iid, k))
                        if key in _PER_IMAGE_ALLOWED
                        else None
                    )
                    ctx = _make_ctx(cancel_event, resolver)
                    processed = module.run([current], modules[key], ctx)
                    current = processed[0]
                if cancelled:
                    break
                target = _safe_output_path(
                    current, output_dir, modules["export"], source_paths
                )
                save_image(current.image, target, **_export_kwargs(modules["export"]))
                results.append(
                    ItemResult(current.item_id, Path(src.path), target, True)
                )
            except Exception as exc:  # 单张失败不中断整批
                results.append(
                    ItemResult(
                        src.item_id,
                        Path(src.path),
                        None,
                        False,
                        f"{type(exc).__name__}: {exc}",
                    )
                )
            finally:
                del current
            done += 1
            _emit(progress_cb, done, total, "导出")
    else:
        items: list[ImageItem] = []
        for seq, src in enumerate(sources, 1):
            if _cancelled(cancel_event):
                cancelled = True
                break
            current = None
            try:
                current = _load_as_item(src, seq)
                for key, module in pipeline_before:
                    if _cancelled(cancel_event):
                        cancelled = True
                        break
                    if not modules[key]["enabled"]:
                        continue
                    ctx = _make_ctx(
                        cancel_event, lambda iid, k=key: params_for(iid, k)
                    )
                    current = module.run([current], modules[key], ctx)[0]
                if cancelled:
                    break
                items.append(current)
            except Exception as exc:
                results.append(
                    ItemResult(
                        src.item_id,
                        Path(src.path),
                        None,
                        False,
                        f"{type(exc).__name__}: {exc}",
                    )
                )
            finally:
                del current
            done += 1
            _emit(progress_cb, done, total, "裁剪")

        if not cancelled and items:
            _emit(progress_cb, done, total, "拼接")
            try:
                ctx = _make_ctx(cancel_event, None)
                collaged = collage.run(items, modules["collage"], ctx)[0]
                _emit(progress_cb, done, total, "调色后")
                for key, module in pipeline_after:
                    if _cancelled(cancel_event):
                        cancelled = True
                        break
                    if not modules[key]["enabled"]:
                        continue
                    # 启用拼接后：adjust_after 与 watermark 仅使用全局参数（契约 5.3）
                    collaged = module.run([collaged], modules[key], ctx)[0]
                if not cancelled:
                    target = _safe_output_path(
                        collaged, output_dir, modules["export"], source_paths
                    )
                    save_image(
                        collaged.image, target, **_export_kwargs(modules["export"])
                    )
                    results.append(
                        ItemResult(
                            collaged.item_id,
                            collaged.source_path,
                            target,
                            True,
                        )
                    )
            except Exception as exc:
                first = items[0]
                results.append(
                    ItemResult(
                        first.item_id,
                        first.source_path,
                        None,
                        False,
                        f"{type(exc).__name__}: {exc}",
                    )
                )
            finally:
                items.clear()
            _emit(progress_cb, done, total, "导出")

    return BatchResult(
        status="cancelled" if cancelled else "completed",
        total=total,
        success_count=sum(1 for r in results if r.success),
        failure_count=sum(1 for r in results if not r.success),
        results=results,
        effective_output_dir=output_dir,
    )
