"""run_batch 执行器测试（契约 3、5、8、9）。"""

from __future__ import annotations

import threading

import pytest
from PIL import Image

from glowline.core.engine import run_batch
from glowline.core.models import ProgressInfo, SourceImage


def _make_params(**module_overrides):
    params = {
        "modules": {
            "adjust_before": {"enabled": False},
            "crop": {"enabled": False},
            "collage": {"enabled": False},
            "adjust_after": {"enabled": False},
            "watermark": {"enabled": False},
            "export": {"format": "PNG"},
        },
        "per_image": {},
    }
    for name, fields in module_overrides.items():
        params["modules"][name].update(fields)
    return params


def _sources(folder, names):
    paths = []
    for i, name in enumerate(names):
        p = folder / name
        Image.new("RGB", (60, 40), (200, 30, 30)).save(p)
        paths.append(SourceImage(item_id=f"id-{i}", path=p))
    return paths


def test_empty_sources_raises(tmp_path):
    with pytest.raises(ValueError, match="没有可处理的图片"):
        run_batch([], _make_params())


@pytest.mark.parametrize(
    "overrides",
    [
        {"export": {"format": "GIF"}},
        {"export": {"quality": 101}},
        {"export": {"compress_level": -1}},
        {"crop": {"enabled": True, "ratio": "2:1"}},
        {"adjust_before": {"enabled": True, "brightness": 2.5}},
        {"watermark": {"enabled": True, "size_ratio": 5.0}},
        {"collage": {"enabled": True, "background": [300, 0, 0]}},
    ],
)
def test_invalid_params_raise_before_processing(tmp_path, overrides):
    sources = _sources(tmp_path, ["a.png"])
    with pytest.raises(ValueError):
        run_batch(sources, _make_params(**overrides))
    assert list((tmp_path / "output").glob("*")) == []


def test_per_image_validation(tmp_path):
    sources = _sources(tmp_path, ["a.png"])
    params = _make_params()
    params["per_image"] = {"id-0": {"adjust_before": {"brightness": 9.0}}}
    with pytest.raises(ValueError, match="brightness"):
        run_batch(sources, params)

    params["per_image"] = {"id-0": {"adjust_before": {"enabled": True}}}
    with pytest.raises(ValueError, match="不支持的字段"):
        run_batch(sources, params)


def test_normal_batch_naming_and_no_overwrite(tmp_path):
    sources = _sources(tmp_path, ["a.png", "b.png", "中文图.png"])
    params = _make_params(
        adjust_before={"enabled": True, "brightness": 1.0},
        crop={"enabled": True, "ratio": "1:1"},
        watermark={"enabled": True, "text": "WM", "rx": 0.2, "ry": 0.8},
    )
    progress: list[ProgressInfo] = []
    result = run_batch(sources, params, progress_cb=progress.append)

    assert result.status == "completed"
    assert result.total == 3
    assert result.success_count == 3
    assert result.failure_count == 0
    assert result.effective_output_dir == tmp_path / "output"
    assert [p.name for p in sorted(result.effective_output_dir.glob("*"))] == [
        "a_001.png",
        "b_002.png",
        "中文图_003.png",
    ]
    assert [p.done for p in progress] == [1, 2, 3]
    assert all(p.stage == "导出" for p in progress)
    for item in sources:
        assert item.path.exists()

    # 重跑时防覆盖追加 -1，不覆盖已有输出
    result2 = run_batch(sources, params)
    assert result2.success_count == 3
    assert (tmp_path / "output" / "a_001-1.png").exists()


def test_per_image_override_applies_only_to_target(tmp_path):
    sources = _sources(tmp_path, ["a.png", "b.png"])
    params = _make_params(adjust_before={"enabled": True, "brightness": 1.0})
    params["per_image"] = {"id-0": {"adjust_before": {"brightness": 0.2}}}
    result = run_batch(sources, params)
    assert result.success_count == 2
    with Image.open(result.results[0].output_path) as im0:
        r0 = im0.convert("RGB").getpixel((30, 20))[0]
    with Image.open(result.results[1].output_path) as im1:
        r1 = im1.convert("RGB").getpixel((30, 20))[0]
    assert r0 < 100 and r1 > 150


def test_collage_capacity_checked_before_processing(tmp_path):
    sources = _sources(tmp_path, ["a.png", "b.png", "c.png"])
    params = _make_params(collage={"enabled": True, "mode": "grid", "rows": 1, "cols": 2})
    with pytest.raises(ValueError, match="网格容量不足"):
        run_batch(sources, params)
    assert not (tmp_path / "output").exists()


def test_collage_path_single_output_and_global_watermark(tmp_path):
    sources = _sources(tmp_path, ["a.png", "b.png", "c.png"])
    params = _make_params(
        collage={"enabled": True, "mode": "grid", "rows": 1, "cols": 3},
        watermark={"enabled": True, "text": "WM", "opacity": 1.0, "rx": 0.5, "ry": 0.5},
    )
    params["per_image"] = {"id-0": {"watermark": {"rx": 0.1, "ry": 0.1}}}
    progress: list[ProgressInfo] = []
    result = run_batch(sources, params, progress_cb=progress.append)

    assert result.status == "completed"
    assert result.total == 3
    assert len(result.results) == 1
    assert result.success_count == 1
    assert result.results[0].output_path.name == "a_001.png"
    assert result.results[0].item_id.startswith("collage-")
    with Image.open(result.results[0].output_path) as out:
        assert out.size == (180, 40)
    assert [p.done for p in progress] == [1, 2, 3, 3, 3, 3]
    assert any(p.stage == "拼接" for p in progress)


def test_single_failure_does_not_stop_batch(tmp_path):
    sources = _sources(tmp_path, ["a.png", "bad.png", "c.png"])
    (tmp_path / "bad.png").write_text("not an image", encoding="utf-8")
    result = run_batch(sources, _make_params())
    assert result.status == "completed"
    assert result.success_count == 2
    assert result.failure_count == 1
    assert result.results[1].success is False
    assert result.results[1].output_path is None
    assert result.results[1].error


def test_cancel_before_start(tmp_path):
    sources = _sources(tmp_path, ["a.png", "b.png"])
    event = threading.Event()
    event.set()
    result = run_batch(sources, _make_params(), cancel_event=event)
    assert result.status == "cancelled"
    assert result.results == []
    assert not (tmp_path / "output").exists()


def test_cancel_mid_batch_keeps_finished_outputs(tmp_path):
    sources = _sources(tmp_path, ["a.png", "b.png", "c.png"])
    event = threading.Event()

    def on_progress(info: ProgressInfo):
        if info.done >= 1:
            event.set()

    result = run_batch(sources, _make_params(), progress_cb=on_progress, cancel_event=event)
    assert result.status == "cancelled"
    assert len(result.results) == 1
    assert result.results[0].success is True
    assert result.results[0].output_path.exists()


def test_output_dir_same_as_source_never_overwrites_sources(tmp_path):
    sources = _sources(tmp_path, ["a.png", "b.png"])
    params = _make_params(export={"output_dir": str(tmp_path)})
    result = run_batch(sources, params)
    assert result.success_count == 2
    for src in sources:
        with Image.open(src.path) as orig:
            assert orig.size == (60, 40)
    assert (tmp_path / "a_001.png").exists()
    assert (tmp_path / "b_002.png").exists()
