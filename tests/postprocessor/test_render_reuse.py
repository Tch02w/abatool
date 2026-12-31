import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from modules.postprocessor.cache import (
    invalidate_content_fingerprint,
    save_json_cache,
    stable_config_hash,
)
from modules.postprocessor.gif_playback import Playback, retime_copy, validate_duration
from modules.postprocessor.paths import result_root_for_odb
from modules.postprocessor.postprocess_core import build_gifs, finalize_render_output
from modules.postprocessor.process_runner import ProcessCancelled
from modules.postprocessor.render_integrity import MANIFEST, verify_render_manifest
from modules.postprocessor.render_reuse import RenderCache, render_snapshot
from modules.postprocessor.result_assets import (
    GROUP_MEMBER_MANIFEST_NAME,
    INCOMPLETE_OUTPUT_MARKER,
    write_group_member_manifest,
)
from modules.postprocessor.source_identity import capture_odb_identity
from tests.postprocessor.test_render_integrity import render_case

FIELD = "PILE_U_MAG"
GIF = "animations/PILE_U_MAG.gif"


@pytest.mark.parametrize("custom", [True, False])
def test_duration_preflight_counts_only_available_animation_frames(custom):
    other = "PILE_CON_DAMAGET"
    config = {"odb_path": "pile.odb", "settings": {"animation_duration_seconds": 0.01}}
    if custom:
        config["output_selection"] = {
            "staticFields": [other],
            "animationFields": [FIELD],
        }
    scan = {
        "frame_catalog": [
            {"ranges": {FIELD: {}}},
            {"ranges": {FIELD: {}}},
            {"ranges": {}},
        ]
    }
    with pytest.raises(ValueError, match=r"pile.odb.*PILE_U_MAG.*2 个源帧.*0.02"):
        validate_duration(config, scan)
    config["settings"]["animation_duration_seconds"] = 0.02
    validate_duration(config, scan)
    if custom:
        for row in scan["frame_catalog"]:
            row["ranges"][other] = {}
        validate_duration(config, scan)
        config["output_selection"]["animationFields"] = []
        config["settings"]["animation_duration_seconds"] = 0.01
        validate_duration(config, scan)


def noop():
    pass


def setup(tmp_path, full=False, still=True, animation=True, *, scan=False, published_config=False,
          peer=False, standalone=False, backgrounds=None):
    odb = tmp_path / "model.odb"
    odb.write_bytes(b"model")
    source = capture_odb_identity(odb)
    root = result_root_for_odb(odb) if peer or standalone else tmp_path
    group = "model" if standalone else "group"
    folder = "未分组" if standalone else "group"
    out = root / folder / "batch_001/model"
    config = render_case(out)
    config.update(
        odb_path=str(odb),
        output_dir=str(out),
        settings={"animation_fps": 25, "image_width": 900},
        comparison_group=group,
        legend_ranges={FIELD: {"min": 0, "max": 1}},
    )
    asset = Path(config["source_output_dir"])
    if backgrounds:
        config["settings"].update(backgrounds)
    if full:
        (asset / "rebar").mkdir()
        (asset / "rebar/rebar_element_stress_force_timehistory.csv").write_text(
            "InstanceName,ElementLabel\n"
        )
    else:
        config["output_selection"] = {
            "data": [],
            "staticFields": [FIELD] if still else [],
            "animationFields": [FIELD] if animation else [],
        }
        if not still or not animation:
            metadata = json.loads((out / "metadata.json").read_bytes())
            metadata["applied_legend_ranges"][
                "animation" if not animation else "static"
            ] = {}
            (out / "metadata.json").write_text(json.dumps(metadata))
            shutil.rmtree(out / ("frames" if not animation else "contours"))
    cache = tmp_path / "cache"
    if scan:
        config["scan_fields"] = [FIELD]
        config["legend_scan_sequences"] = {FIELD: [0, 2]}
    if published_config:
        config["animation_legend_ranges"] = {FIELD: {"min": 0, "max": 12}}
        (out / "job_config.json").write_text(json.dumps(config))
        meta = json.loads((out / "metadata.json").read_bytes())
        meta["contour_sequences"] = [FIELD]
        for rule in meta["applied_legend_ranges"].values():
            rule[FIELD]["mode"] = "fixed"
        (out / "metadata.json").write_text(json.dumps(meta))
    if peer or standalone:
        if standalone:
            config["pile_concrete_set"] = "C"
        config["require_fixed_legends"] = not standalone
        meta = json.loads((out / "metadata.json").read_bytes())
        meta["comparison_group"] = config["comparison_group"]
        for key, kind, high in (("legend_ranges", "static", 1), ("animation_legend_ranges", "animation", 12)):
            config[key] = meta[key] = {FIELD: dict(min=0, max=high, comparison_group=group)}
            meta["applied_legend_ranges"][kind][FIELD] = dict(mode="fixed", min=0, max=high)
        (out / "metadata.json").write_text(json.dumps(meta))
        (out / "job_config.json").write_text(json.dumps(config))
    log = []
    producer = RenderCache(cache, source, "2025", config, log.append)
    receipt = finalize_render_output(out, 25, render_config=config, **(backgrounds or {}))
    write_group_member_manifest(
        out,
        asset_dir=asset,
        comparison_group=group,
        odb_path=odb,
        content_fingerprint=source.fingerprint,
        numeric_config_hash="data",
    )
    producer.remember()
    target = root / ("对比组乙" if peer else folder) / "batch_002/model"
    target.mkdir(parents=True)
    config.update(output_dir=str(target), render_request_id="next")
    if peer:
        config["comparison_group"] = target.parent.parent.name
        for key in ("legend_ranges", "animation_legend_ranges"):
            config[key][FIELD]["comparison_group"] = config["comparison_group"]

    def consume(check=noop, version="2025", *, cross=False):
        return RenderCache(
            cache, capture_odb_identity(odb), version, config, log.append
        ).restore(check, reuse_matching_groups=cross)

    return consume, out, target, config, receipt, log


@pytest.mark.parametrize("full", [False, True])
def test_matching_group_is_opt_in_and_publishes_independent_images(tmp_path, full):
    consume, out, target, config, receipt, log = setup(tmp_path, full=full, peer=True)
    assert consume() is None and not list(target.iterdir())
    originals = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert consume(cross=True)["files"] == receipt["files"]
    meta = json.loads((target / "metadata.json").read_bytes())
    for key in ("comparison_group", "legend_ranges", "animation_legend_ranges"):
        assert meta[key] == config[key]
    assert meta["group_render_receipt"] == dict(
        request_id="next", status="succeeded", method="reused",
        source_group="group", source_batch="batch_001", source_request_id="current",
    )
    assert "来源对比组 group" in log[-1]
    for name in receipt["files"]:
        assert not (target / name).samefile(out / name)
    assert all(path.read_bytes() == data for path, data in originals.items())


def test_cross_group_retime_keeps_original_group_and_animation(tmp_path):
    consume, out, target, config, _, _ = setup(tmp_path, peer=True)
    original = (out / GIF).read_bytes()
    config["settings"]["animation_fps"] = 10
    assert consume(cross=True) is not None
    receipt = json.loads((target / "metadata.json").read_bytes())["group_render_receipt"]
    assert receipt["method"] == "retimed" and receipt["source_group"] == "group"
    assert (out / GIF).read_bytes() == original != (target / GIF).read_bytes()


@pytest.mark.parametrize("defect", [
    "static", "animation", "standalone", "wrong_group", "job", "missing_job", "unpublished",
    "corrupt", "cancel", "outside", "worker", "version", "frame", "source", "selection", "view", "timeline",
])
def test_matching_group_rejects_unsafe_originals_and_keeps_target_clean(tmp_path, defect, monkeypatch):
    consume, out, target, config, _, _ = setup(tmp_path, peer=True)
    if defect == "static":
        config["legend_ranges"][FIELD]["max"] += 1e-12
    elif defect == "animation":
        config["animation_legend_ranges"][FIELD]["min"] = -0.1
    elif defect == "standalone":
        config["require_fixed_legends"] = False
    elif defect == "wrong_group":
        config["legend_ranges"][FIELD]["comparison_group"] = "other"
    elif defect == "job":
        path = out / "job_config.json"
        job = json.loads(path.read_bytes())
        job["animation_legend_ranges"][FIELD]["max"] = 15
        with path.open("r+b") as stream:
            stream.write(json.dumps(job).encode())
            stream.truncate()
    elif defect == "missing_job":
        (out / "job_config.json").unlink()
    elif defect == "unpublished":
        (out / INCOMPLETE_OUTPUT_MARKER).touch()
    elif defect == "corrupt":
        (out / GIF).write_bytes(b"broken")
    elif defect == "outside":
        target = tmp_path / "elsewhere/对比组乙/batch_002/model"
        target.mkdir(parents=True)
        config["output_dir"] = str(target)
    elif defect == "worker":
        monkeypatch.setattr("modules.postprocessor.render_reuse.abaqus_script", lambda _: Path(__file__))
    elif defect == "frame":
        config["selected_sequence_indices"] = [0]
    elif defect == "source":
        Path(config["odb_path"]).write_bytes(b"changed")
    elif defect == "selection":
        config["output_selection"]["animationFields"] = []
    elif defect == "view":
        config["settings"]["camera_up_vector"] = [0, 1, 0]
    elif defect == "timeline":
        (out / "asset/data/timeline_alignment.csv").write_text("broken")
    if defect == "cancel":
        def cancel_after_copy():
            if any(target.glob(".render-*/animations/*.gif")):
                raise ProcessCancelled("stop")
        with pytest.raises(ProcessCancelled):
            consume(cancel_after_copy, cross=True)
    else:
        assert consume(version="2024" if defect == "version" else "2025", cross=True) is None
    assert not list(target.iterdir())


@pytest.mark.parametrize("data", [["RF3", "U3"], ["AXIAL", "MOMENT"], ["FULL"], ["H_CFN3"]])
def test_change_data_only_preserves_visual_inputs_and_uses_current_asset(tmp_path, data):
    consume, out, target, config, receipt, log = setup(tmp_path)
    original = (out / MANIFEST).read_bytes()
    asset = tmp_path / "new_data"
    shutil.copytree(out / "asset", asset)
    config["source_output_dir"] = str(asset)
    config["output_selection"]["data"] = data
    result = consume()
    assert result["outputSelection"] == config["output_selection"]
    assert result["files"] == receipt["files"]
    verify_render_manifest(target, selection=config["output_selection"])
    assert (out / MANIFEST).read_bytes() == original
    assert "数据按本次选择输出" in log[-1]
    meta = json.loads((target / "metadata.json").read_bytes())
    assert meta["numeric_cache_source"] == str(asset)
    assert meta["group_render_receipt"]["source_data"] == []
    assert meta["group_render_receipt"]["source_batch"] == "batch_001"


def test_only_still_coverage_outside_selection_is_irrelevant(tmp_path):
    _, _, _, cfg, _, _ = setup(tmp_path, animation=False, scan=True)
    cfg["selected_sequence_indices"] = [0, 2]
    still = render_snapshot(cfg)
    cfg["output_selection"]["data"] = [FIELD]
    cfg["legend_scan_sequences"][FIELD] = [0, 1, 2]
    assert render_snapshot(cfg) == still
    assert cfg["legend_scan_sequences"][FIELD] == [0, 1, 2]
    cfg["legend_scan_sequences"][FIELD] = [1, 2]
    assert render_snapshot(cfg) != still


def test_data_only_scan_fields_do_not_change_images_or_stale_metadata(tmp_path):
    consume, out, target, config, _, _ = setup(tmp_path, scan=True)
    other = "PILE_CON_S_MISES"
    config["output_selection"]["data"] = [other]
    config["scan_fields"].insert(0, other)
    config["legend_scan_sequences"][other] = [0, 1, 2]
    config["unavailable_fields"]["SOIL_PEEQ_XZ"] = {"field_absent": [2]}
    config["settings"]["animation_fps"] = 50
    result = consume()
    assert result["animation_timing"]["fields"][FIELD]["seconds"] == 0.04
    verify_render_manifest(target, selection=config["output_selection"])
    meta = json.loads((target / "metadata.json").read_bytes())
    assert meta["unavailable_fields"] == config["unavailable_fields"]
    assert meta["group_render_receipt"]["method"] == "retimed"
    assert (target / GIF).read_bytes() != (out / GIF).read_bytes()


@pytest.mark.parametrize("change", [
    "unavailable_fields", "legend_scan_sequences", "scan_fields", "selection", "timeline",
    "animation_range", "bad_data", "missing_coverage", "unavailable_key", "corrupt_file",
])
def test_changed_data_cannot_bypass_visual_checks(tmp_path, change):
    consume, out, target, config, _, _ = setup(tmp_path, scan=True)
    config["output_selection"]["data"] = ["RF3"]
    if change == "unavailable_fields":
        config["unavailable_fields"][FIELD]["field_absent"] = [0]
    elif change == "legend_scan_sequences":
        config["legend_scan_sequences"][FIELD] = [2]
    elif change == "scan_fields":
        config["scan_fields"] = []
    elif change == "selection":
        config["output_selection"]["staticFields"] = []
    elif change == "timeline":
        (out / "asset/data/selected_timeline_alignment.csv").write_bytes(b"new timeline")
    elif change == "animation_range":
        config["animation_legend_ranges"] = {FIELD: {"min": 0, "max": 1}}
    elif change == "bad_data":
        config["output_selection"]["data"] = ["unknown"]
    elif change == "missing_coverage":
        del config["legend_scan_sequences"]
    elif change == "unavailable_key":
        del config["unavailable_fields"]
    elif change == "corrupt_file":
        (out / GIF).write_bytes(b"corrupt")
    assert consume() is None
    assert not list(target.iterdir())


@pytest.mark.parametrize("only_gif", [True, False])
def test_narrowing_drops_other_outputs_and_regenerates_receipts(tmp_path, only_gif):
    consume, out, target, cfg, original, log = setup(tmp_path, scan=True, published_config=True)
    before = (out / MANIFEST).read_bytes()
    selection = cfg["output_selection"]
    selection["data"] = ["U3"]
    if only_gif:
        selection["staticFields"] = []
        cfg["legend_ranges"] = {}
        cfg["settings"]["animation_fps"] = 50
    else:
        selection["animationFields"] = []
        cfg["animation_legend_ranges"] = {}
        cfg["legend_scan_sequences"][FIELD] = [2]
    result = consume()
    assert "仅保留本次勾选" in log[-1]
    assert result["outputSelection"] == selection
    verify_render_manifest(target, selection=selection)
    assert (out / MANIFEST).read_bytes() == before
    assert set(result["files"]) == {
        k for k in original["files"] if k.endswith(".gif") == only_gif
    }
    meta = json.loads((target / "metadata.json").read_bytes())
    assert meta["group_render_receipt"]["source_fields"] == {
        "staticFields": [FIELD], "animationFields": [FIELD],
    }
    assert meta["group_render_receipt"]["source_data"] == []
    assert meta["legend_ranges"] == cfg["legend_ranges"]
    assert meta["animation_legend_ranges"] == cfg["animation_legend_ranges"]
    assert meta["contour_sequences"] == selection["animationFields"]
    assert set(meta["applied_legend_ranges"]["animation"]) == set(selection["animationFields"])
    assert set(meta["applied_legend_ranges"]["static"]) == set(selection["staticFields"])
    assert result["white_png_count"] == result["transparent_png_count"] == int(not only_gif)
    assert result["export_white_background_png"] is (not only_gif)
    assert result["export_transparent_background_png"] is (not only_gif)
    assert set(result["gif_layouts"]) == set(result["animations"]) == set(selection["animationFields"])
    if only_gif:
        assert meta["static_contour_legend_mode"] == "not_rendered"
        assert result["animation_timing"]["fields"][FIELD]["seconds"] == 0.04
        assert (out / GIF).read_bytes() != (target / GIF).read_bytes()
    else:
        assert meta["animation_legend_mode"] == "not_rendered"
        assert result["animation_timing"]["fields"] == {}
        for name in result["files"]:
            assert (target / name).read_bytes() == (out / name).read_bytes()
    assert len(list((tmp_path / "cache").rglob("payload.json"))) == 1


@pytest.mark.parametrize("defect", [
    "bad_config", "forged", "missing_config", "other_group", "image", "discarded_file",
    "coverage", "camera", "range", "new_variable", "source", "timeline", "version", "interrupted",
])
def test_reduced_selection_fails_closed_on_mismatched_original(tmp_path, defect):
    consume, out, target, cfg, _, _ = setup(tmp_path, scan=True, published_config=True)
    cfg["output_selection"]["animationFields"] = []
    cfg["animation_legend_ranges"] = {}
    source_config = out / "job_config.json"
    if defect in ("bad_config", "forged"):
        original = json.loads(source_config.read_bytes())
        original["settings"]["image_width"] = cfg["settings"]["image_width"] = 700
        if defect == "bad_config":
            cfg["settings"]["image_width"] = 900
        # Open the hidden receipt in place, preserving its Windows attributes.
        with source_config.open("r+b") as stream:
            stream.write(b"not JSON" if defect == "bad_config" else json.dumps(original).encode())
            stream.truncate()
    elif defect == "missing_config":
        source_config.unlink()
    elif defect == "other_group":
        cfg["comparison_group"] = "other"
    elif defect == "image":
        (out / f"contours/{FIELD}_LAST.png").write_bytes(b"corrupt")
    elif defect == "discarded_file":
        (out / GIF).write_bytes(b"corrupt")
    elif defect == "coverage":
        cfg["legend_scan_sequences"][FIELD] = [0]
    elif defect == "camera":
        cfg["settings"]["camera_up_vector"] = [0, 1, 0]
    elif defect == "range":
        cfg["legend_ranges"][FIELD]["max"] = 111
    elif defect == "new_variable":
        cfg["output_selection"]["staticFields"].append("SOIL_PEEQ_XZ")
    elif defect == "source":
        Path(cfg["odb_path"]).write_bytes(b"changed")
    elif defect == "timeline":
        (out / "asset/data/timeline_alignment.csv").write_bytes(b"changed")
    elif defect == "interrupted":
        (out / INCOMPLETE_OUTPUT_MARKER).touch()
    assert consume(version="2024" if defect == "version" else "2025") is None
    assert not list(target.iterdir())


def test_cancel_while_checking_reduced_selection_leaves_no_partial_copy(tmp_path):
    consume, out, target, cfg, _, _ = setup(tmp_path, scan=True, published_config=True)
    cfg["output_selection"]["staticFields"] = []
    cfg["legend_ranges"] = {}

    def cancel():
        if list(target.glob(".render-*")):
            raise ProcessCancelled("stop")

    with pytest.raises(ProcessCancelled):
        consume(cancel)
    assert not list(target.iterdir())
    verify_render_manifest(out)


def test_v1_exact_validation_seeds_visual_cache_without_chaining_copies(tmp_path):
    consume, out, target, config, _, _ = setup(tmp_path)
    cache = tmp_path / "cache"
    source = capture_odb_identity(Path(config["odb_path"]))
    previous = next(cache.rglob("payload.json"))
    ref = json.loads(previous.read_bytes())
    snapshot = json.loads((previous.parent / "cache_metadata.json").read_bytes())["config_snapshot"]
    invalidate_content_fingerprint(cache, source.fingerprint)
    v1 = {k: v for k, v in config.items()
          if k not in ("output_dir", "source_output_dir", "render_request_id", "settings")}
    v1["settings"] = {"image_width": 900}
    snapshot.update(render_pipeline_version=1, inputs=stable_config_hash(v1))
    save_json_cache(cache, "render", source.path, source.fingerprint, "2025", ref,
                    config_hash=stable_config_hash(snapshot), config_snapshot=snapshot, source_identity=source)
    config["output_selection"]["data"] = ["RF3"]
    assert consume() is None
    config["output_selection"]["data"] = []
    assert consume()
    assert len(list(cache.rglob("payload.json"))) == 2
    config.update(output_dir=str(tmp_path / "group/batch_003/model"), render_request_id="third")
    third = Path(config["output_dir"])
    third.mkdir(parents=True)
    config["output_selection"]["data"] = ["RF3"]
    assert consume()
    meta = json.loads((third / "metadata.json").read_bytes())
    assert meta["group_render_receipt"]["source_batch"] == out.parent.name
    assert (target / GIF).read_bytes() == (third / GIF).read_bytes()


@pytest.mark.parametrize(
    ("full", "still", "animation"),
    [
        (True, True, True),
        (False, True, True),
        (False, True, False),
        (False, False, True),
    ],
)
def test_reuse_publishes_independent_verified_files(tmp_path, full, still, animation, monkeypatch):
    consume, out, target, config, receipt, log = setup(tmp_path, full, still, animation)
    from modules.postprocessor import render_reuse

    writes = []
    save = render_reuse.save_json

    def record(path, value):
        if path.name == MANIFEST:
            writes.append(value["files"])
        save(path, value)

    monkeypatch.setattr(render_reuse, "save_json", record)
    result = consume()
    assert writes == [receipt["files"]]
    assert result["files"] == receipt["files"] and "复用已发布" in log[-1]
    verify_render_manifest(target, selection=config.get("output_selection"))
    assert (target / "frames").exists() is full
    meta = json.loads((target / "metadata.json").read_bytes())
    assert meta["group_render_receipt"] == {
        "method": "reused",
        "status": "succeeded",
        "request_id": "next",
        "source_request_id": "current",
        "source_batch": "batch_001",
    }
    for name in result["files"]:
        assert not (target / name).samefile(out / name)
        assert (target / name).read_bytes() == (out / name).read_bytes()
    assert not list((tmp_path / "cache").rglob("*.gif"))
    assert not list((tmp_path / "cache").rglob("*.png"))


@pytest.mark.parametrize(("fps", "duration", "ms"), [(37, None, 50), (25, 1.155, 1160)])
def test_retime_uses_source_count_for_repeated_images(tmp_path, fps, duration, ms):
    consume, out, target, config, receipt, log = setup(tmp_path)
    original = (out / GIF).read_bytes()
    config["settings"].update(animation_fps=fps, animation_duration_seconds=duration)
    result = consume()
    assert result["animations"][FIELD] == 2 and "仅调整" in log[-1]
    assert result["animation_timing"]["fields"][FIELD]["seconds"] == ms / 1000
    with Image.open(target / GIF) as image:
        assert image.n_frames == 1 and image.info["duration"] == ms
    verify_render_manifest(target, selection=config["output_selection"])
    assert (out / GIF).read_bytes() == original
    assert result["files"][GIF] != receipt["files"][GIF]


@pytest.mark.parametrize(
    "defect",
    [
        "file",
        "extra",
        "manifest",
        "member",
        "metadata",
        "incomplete",
        "moved",
        "cache",
        "source",
        "timeline",
        "version",
        "range",
        "selection",
        "frame",
        "group",
        "camera",
        "resolution",
        "labels",
        "coverage",
        "background",
        "worker",
    ],
)
def test_mismatch_requires_worker_and_keeps_target_clean(tmp_path, defect, monkeypatch):
    consume, out, target, config, _, _ = setup(tmp_path)
    if defect in ("file", "extra", "manifest", "member", "metadata", "incomplete"):
        rel = {
            "file": GIF,
            "extra": "animations/unexpected.gif",
            "manifest": MANIFEST,
            "member": GROUP_MEMBER_MANIFEST_NAME,
            "metadata": "metadata.json",
            "incomplete": INCOMPLETE_OUTPUT_MARKER,
        }[defect]
        # CREATE_ALWAYS fails on hidden receipts on Windows. Alter the existing
        # file in place without clearing the attributes used by the application.
        path = out / rel
        with path.open("r+b" if path.exists() else "xb") as stream:
            stream.write(b"broken")
    elif defect == "moved":
        out.rename(out.with_name("moved"))
    elif defect == "cache":
        next((tmp_path / "cache").rglob("payload.json")).write_text("{}")
    elif defect == "source":
        Path(config["odb_path"]).write_bytes(b"different")
    elif defect == "timeline":
        (out / "asset/data/timeline_alignment.csv").write_text("broken")
    elif defect == "range":
        config["legend_ranges"][FIELD]["max"] = 2
    elif defect == "selection":
        config["output_selection"]["animationFields"] = []
    elif defect == "frame":
        config["selected_sequence_indices"] = [1]
    elif defect == "group":
        config["comparison_group"] = "other"
    elif defect == "camera":
        config["settings"]["camera_up_vector"] = [1, 0, 0]
    elif defect == "resolution":
        config["settings"]["image_width"] = 1000
    elif defect == "background":
        config["settings"]["export_white_background_png"] = False
    elif defect == "labels":
        config["longitudinal_labels"] = {"PILE": [10]}
    elif defect == "coverage":
        config["legend_scan_sequences"] = {FIELD: [0]}
    elif defect == "worker":
        monkeypatch.setattr(
            "modules.postprocessor.render_reuse.abaqus_script", lambda _: Path(__file__)
        )
    assert consume(version="2024" if defect == "version" else "2025") is None
    assert not list(target.iterdir())


def test_odb_cache_clear_and_cancellation_do_not_affect_published_results(tmp_path):
    consume, out, target, config, _, _ = setup(tmp_path)
    checks = 0

    def cancel():
        nonlocal checks
        checks += 1
        if checks == 3:
            raise ProcessCancelled("cancel")

    with pytest.raises(ProcessCancelled):
        consume(cancel)
    assert not list(target.iterdir())
    source = capture_odb_identity(Path(config["odb_path"]))
    assert invalidate_content_fingerprint(tmp_path / "cache", source.fingerprint) == [
        tmp_path / "cache/render" / source.fingerprint
    ]
    assert consume() is None
    verify_render_manifest(out, selection=config["output_selection"])


@pytest.mark.parametrize(
    "bad", ["delay", "frame_count", "offset", "digest", "size", "signature"]
)
def test_unsafe_retime_never_passes_validation(tmp_path, bad):
    _, out, _, _, receipt, _ = setup(tmp_path)
    copy = tmp_path / "copy.gif"
    shutil.copyfile(out / GIF, copy)
    layout = receipt["gif_layouts"][FIELD]
    if bad == "frame_count":
        layout["runs"][0][1] = 1
    if bad == "offset":
        layout["runs"][0][0] += 1
    if bad == "digest":
        layout["runs"][0][2] = "a" * 64
    if bad == "size":
        layout["size"] = [1, 1]
    if bad == "signature":
        with copy.open("r+b") as stream:
            stream.seek(layout["runs"][0][0])
            stream.write(b"x")
    with pytest.raises(ValueError):
        retime_copy(
            copy, layout, Playback(2, 25, 900 if bad == "delay" else None), noop
        )


@pytest.mark.parametrize("fps,duration", [(11, None), (60, None), (30, 2.317)])
def test_multi_palette_retime_matches_fresh_encode(tmp_path, fps, duration):
    frames = tmp_path / "frames/field"
    frames.mkdir(parents=True)
    for i, tone in enumerate([25, 20, 20, 40, 80, 20, 50, 50, 50, 210, 10]):
        Image.new("RGB", (18, 14), (tone, i // 4 * 50, 0)).save(frames / f"{i:04}.png")
    layouts = {}
    build_gifs(tmp_path, fps=25, layouts=layouts)
    copy = tmp_path / "work.gif"
    path = tmp_path / "animations/field.gif"
    shutil.copyfile(path, copy)
    retime_copy(copy, layouts["field"], Playback(11, fps, duration), noop)
    build_gifs(tmp_path, fps=fps, duration_seconds=duration)
    assert copy.read_bytes() == path.read_bytes()
