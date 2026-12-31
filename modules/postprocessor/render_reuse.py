"""Reuse only original, published renders. The cache holds references, never images."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from .cache import cache_entry_dir, load_json_cache, save_json_cache, stable_config_hash
from .config import abaqus_script, save_json
from .file_attributes import hide_internal_result_json_files
from .gif_playback import Playback, retime_copy, timing
from .numeric_integrity import SELECTED, TIMELINE, file_digest
from .output_selection import normalize_selection
from .paths import APP_NAME
from .render_integrity import (
    MANIFEST,
    MANUAL_VIEW_BASIS,
    render_image_paths,
    verify_render_files,
    verify_render_manifest,
)
from .render_subset import narrow_output, projected_config, selection_digest_reader
from .result_assets import (
    GROUP_MEMBER_MANIFEST_NAME,
    INCOMPLETE_OUTPUT_MARKER,
    SHARED_DATA_ROOT_NAME,
)
from .white_background import finish_white_pngs

_INVALID = (
    csv.Error,
    OSError,
    ValueError,
    TypeError,
    AttributeError,
    KeyError,
    IndexError,
    OverflowError,
)
_BATCH = re.compile(r"[a-zA-Z0-9_-]+")


def _visual_selection(selection):
    normalized = normalize_selection(selection)
    return {name: normalized[name] for name in ("staticFields", "animationFields")}


def _input_hash(config, *, visual_only):
    inputs = {
        key: value
        for key, value in config.items()
        if key
        not in {"output_dir", "source_output_dir", "render_request_id", "settings"}
    }
    inputs["settings"] = {
        key: value
        for key, value in config["settings"].items()
        if key
        not in {"animation_duration_seconds", "animation_fps", "parallel_odb_workers"}
    }
    if visual_only:
        # Numeric tables have their own identity. Only project prescan records
        # for fields the worker actually draws. Keep absent keys distinct from
        # empty records (legacy requests do their own damage checks).
        selection = _visual_selection(config["output_selection"])
        inputs["output_selection"] = selection
        fields = set(selection["staticFields"]) | set(selection["animationFields"])
        if "scan_fields" in inputs:
            inputs["scan_fields"] = [name for name in inputs["scan_fields"] if name in fields]
        for key in ("unavailable_fields", "legend_scan_sequences"):
            if key in inputs:
                inputs[key] = {name: rows for name, rows in inputs[key].items() if name in fields}
        # Adding a per-frame table can expand coverage outside the still's
        # legend. Retain every selected index and every animation index.
        if inputs.get("selected_sequence_indices") and "legend_scan_sequences" in inputs:
            selected = set(inputs["selected_sequence_indices"])
            coverage = inputs["legend_scan_sequences"]
            for name in set(selection["staticFields"]).difference(selection["animationFields"]):
                if name in coverage:
                    coverage[name] = [i for i in coverage[name] if i in selected]
    return stable_config_hash(inputs)


def render_snapshot(config):
    """Bind all visual inputs, including the worker code and ordered time rows."""
    selective = bool(config.get("output_selection"))
    data = Path(config["source_output_dir"])
    deps = [TIMELINE]
    if (data / SELECTED).is_file():
        deps.append(SELECTED)
    if not config.get("output_selection"):
        deps.append("rebar/rebar_element_stress_force_timehistory.csv")
    return {
        "render_pipeline_version": 2 if selective else 1,
        "inputs": _input_hash(config, visual_only=selective),
        "files": {rel: file_digest(data / rel) for rel in deps},
        "worker": {
            name: file_digest(abaqus_script(name))
            for name in ("render_group_contours.py", "render_group_contours_core.py")
        },
    }


def _load_checked(path, digest):
    if path.is_symlink():
        raise ValueError(f"原批次记录不允许链接 {path.name}")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"原批次记录已更改 {path.name}")
    return json.loads(raw)


def _original(out, ref, *, group_dir=None, allow_partial=False):
    # The caller may supply an enumerated sibling group, never a cached path.
    batch = ref["batch"]
    if not _BATCH.fullmatch(batch) or batch == out.parent.name:
        raise ValueError("原批次目录无效")
    src = (group_dir or out.parent.parent) / batch / out.name
    if src.resolve(strict=True) != src or (src / INCOMPLETE_OUTPUT_MARKER).exists():
        raise ValueError("原批次未发布或目录已移动")
    receipt = _load_checked(src / GROUP_MEMBER_MANIFEST_NAME, ref["member"])
    manifest = _load_checked(src / MANIFEST, receipt["render_manifest_sha256"])
    meta = _load_checked(src / "metadata.json", ref["metadata"])
    origin = meta["group_render_receipt"]
    if (
        origin["status"] != "succeeded"
        or origin["request_id"] != ref["request"]
        or ("method" in origin and not (
            allow_partial and origin["method"] == "partial"
            and ref.get("drawn") and ref["drawn"] == origin["drawn"]
        ))
    ):
        raise ValueError("原批次渲染回执不一致")
    return src, manifest, meta, receipt


def _with_group_name(config, name):
    """Change only the three places where the renderer records group provenance."""
    result = dict(config, comparison_group=name)
    for key in ("legend_ranges", "animation_legend_ranges"):
        rules = config[key]
        if any(rule["comparison_group"] != config["comparison_group"] for rule in rules.values()):
            raise ValueError("当前组色标归属不一致")
        result[key] = {field: dict(rule, comparison_group=name) for field, rule in rules.items()}
    return result


def _original_config(src):
    job = src / "job_config.json"
    if job.is_symlink() or not job.is_file():
        raise ValueError("原组任务记录不可用")
    return json.loads(job.read_bytes())


def _check_fixed_limits(actual, requested):
    # The CAE viewport can round bounds to single precision on application.
    if actual["mode"] != "fixed" or not all(
        math.isclose(actual[bound], requested[bound], rel_tol=1e-6)
        for bound in ("min", "max")
    ):
        raise ValueError("实际使用的色标与请求不匹配")


def _verify_group_origin(src, receipt, meta, config, source, *, original=None):
    name = src.parent.parent.name
    if name == "未分组" and config.get("require_fixed_legends") is False:
        # The standalone folder is shared. Receipts and legend rules instead
        # identify the individual model by its logical name.
        name = config["comparison_group"]
    if original is None:
        original = _original_config(src)
    expected = _with_group_name(config, name)
    visual_only = bool(config.get("output_selection"))
    if (
        receipt["kind"] != "comparison_group_member"
        or receipt["comparison_group"] != name or meta["comparison_group"] != name
        or receipt["odb_path"] != str(source.path) or receipt["content_fingerprint"] != source.fingerprint
        or original["output_dir"] != str(src)
        or original["render_request_id"] != meta["group_render_receipt"]["request_id"]
        or meta.get("manual_view_basis") != original.get("manual_view_basis")
        or _input_hash(original, visual_only=visual_only) != _input_hash(expected, visual_only=visual_only)
    ):
        raise ValueError("原组任务与渲染回执不符")
    for kind, key in (("static", "legend_ranges"), ("animation", "animation_legend_ranges")):
        rules = expected[key]
        applied = meta["applied_legend_ranges"][kind]
        if meta[key] != rules or set(applied) != set(rules):
            raise ValueError("原组色标记录不完整")
        for field, actual in applied.items():
            _check_fixed_limits(actual, rules[field])


def _prepare(stage, out, config, ref, check_cancelled, *, legacy, subset=False, group_dir=None, source=None):
    start = perf_counter()
    src, manifest, meta, receipt = _original(out, ref, group_dir=group_dir)
    if meta.get("manual_view_basis") != config.get("manual_view_basis"):
        raise ValueError("原图的手动取景方式不匹配")
    if group_dir is not None:
        _verify_group_origin(src, receipt, meta, config, source)
        for key in ("comparison_group", "legend_ranges", "animation_legend_ranges"):
            meta[key] = config[key]
    original = manifest.get("outputSelection")
    current = config.get("output_selection")
    if subset:
        verify_render_manifest(src, selection=original, check_cancelled=check_cancelled)
        narrow_output(manifest, meta, config)
    elif original != current:
        if (legacy or not original or not current
                or _visual_selection(original) != _visual_selection(current)):
            raise ValueError("图像选择已变化")
        manifest["outputSelection"] = current
    paths = render_image_paths(src, check_cancelled=check_cancelled)
    if subset:
        paths = {name: path for name, path in paths.items() if name in manifest["files"]}
    if not paths or paths.keys() != manifest["files"].keys():
        raise ValueError("原批次图像清单不一致")
    # Use enumerated names only. Never follow a file name from the index.
    for name, path in paths.items():
        check_cancelled()
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    # The final manifest is published below, after retiming and updating the receipt.
    verify_render_files(stage, manifest, selection=current, check_cancelled=check_cancelled)
    finish_white_pngs(stage, manifest, check_cancelled)
    copied = round(1000 * (perf_counter() - start))
    settings = config["settings"]
    fps = int(settings.get("animation_fps", 5))
    duration = settings.get("animation_duration_seconds")
    counts = manifest["animations"]
    new = timing(counts, fps, duration)
    changed = bool(counts) and new != manifest["animation_timing"]
    start = perf_counter()
    if changed:
        for field, count in counts.items():
            name = f"animations/{field}.gif"
            if name not in paths:
                raise ValueError("动画变量与清单不一致")
            path = stage / name
            retime_copy(
                path,
                manifest["gif_layouts"][field],
                Playback(count, fps, duration),
                check_cancelled,
            )
            manifest["files"][name] = {
                "bytes": path.stat().st_size,
                "sha256": file_digest(path),
            }
    costs = {
        "copyAndVerify": copied,
        "gifRetimeAndVerify": round(1000 * (perf_counter() - start)) if changed else 0,
    }
    manifest.update(processing_ms=costs, animation_timing=new)
    meta.pop("cae_render_ms", None)
    meta["numeric_cache_source"] = config["source_output_dir"]
    if "unavailable_fields" in config:
        meta["unavailable_fields"] = config["unavailable_fields"]
    meta["group_render_receipt"] = {
        "request_id": config["render_request_id"],
        "status": "succeeded",
        "method": "retimed" if changed else "reused",
        "source_request_id": ref["request"],
        "source_batch": ref["batch"],
    }
    if group_dir is not None:
        meta["group_render_receipt"]["source_group"] = group_dir.name
    different_data = original != current and original["data"] != current["data"]
    if different_data:
        meta["group_render_receipt"]["source_data"] = original["data"]
    if subset:
        meta["group_render_receipt"]["source_fields"] = _visual_selection(original)
    save_json(stage / "metadata.json", meta)
    save_json(stage / MANIFEST, manifest)
    return manifest, changed, different_data


class RenderCache:
    def __init__(self, root, source, version, config, log):
        self.root = root
        self.source = source
        self.version = version
        self.config = config
        self.log = log
        self.out = Path(config["output_dir"])
        self.converted = []
        self.legacy_key = None
        try:
            self.snapshot = render_snapshot(config)
            self.key = stable_config_hash(self.snapshot)
            if self.snapshot["render_pipeline_version"] == 2:
                self.legacy_key = stable_config_hash({
                    **self.snapshot, "render_pipeline_version": 1,
                    "inputs": _input_hash(config, visual_only=False),
                })
        except _INVALID:
            self.key = None

    def _lookup(self, key, *, allow_partial=False):
        ref = load_json_cache(
            self.root,
            "render",
            self.source.fingerprint,
            self.version,
            key,
            source_identity=self.source,
            verify_snapshot=True,
        )
        # A mixed batch is only a source for the fields actually drawn in it.
        if ref and "drawn" in ref and not allow_partial:
            return None
        return ref

    def _larger_original(self, check_cancelled):
        """Look up a strict superset only after both exact keys miss.

        Reconstruct the original v2 key using the current timeline and worker
        digests. No file path from the old job configuration is ever opened.
        """
        directory = cache_entry_dir(self.root, "render", self.source.fingerprint)
        if not directory.is_dir() or directory.is_symlink() or directory.is_junction():
            return None
        for entry in directory.iterdir():
            check_cancelled()
            if not re.fullmatch("[0-9a-f]{64}", entry.name):
                continue
            try:
                if entry.is_symlink() or entry.is_junction():
                    continue
                ref = self._lookup(entry.name)
                if not ref:
                    continue
                src, manifest, _, _ = _original(self.out, ref)
                old = manifest.get("outputSelection")
                if not old:
                    continue
                path = src / "job_config.json"
                if path.is_symlink() or not path.is_file():
                    continue
                previous = json.loads(path.read_bytes())
                if previous["output_selection"] != old or previous["render_request_id"] != ref["request"]:
                    continue
                narrowed = projected_config(previous, self.config["output_selection"])
                if narrowed is None:
                    continue
                original = dict(self.snapshot, inputs=_input_hash(previous, visual_only=True))
                if stable_config_hash(original) != entry.name:
                    continue
                if _input_hash(narrowed, visual_only=True) == self.snapshot["inputs"]:
                    return ref
            except _INVALID:
                continue
        return None

    def _groups(self, check_cancelled, *, include_peers):
        group = self.out.parent.parent
        root = group.parent
        reserved = {"未分组", "_批次记录", SHARED_DATA_ROOT_NAME}
        if (root != self.source.path.parent / f"{APP_NAME}_Results"
                or self.out.resolve(strict=True) != self.out):
            return
        if self.config.get("require_fixed_legends") is False:
            if group.name == "未分组":
                yield group
            return  # standalone models never borrow named groups, even by opt-in
        if (self.config.get("require_fixed_legends") is not True
                or self.config["comparison_group"] != group.name or group.name in reserved):
            return
        yield group
        if not include_peers:
            return
        for peer in root.iterdir():
            check_cancelled()
            if peer == group or peer.name in reserved or peer.is_symlink() or peer.is_junction() or not peer.is_dir():
                continue
            yield peer

    def _matching_group(self, check_cancelled):
        """Probe the existing exact visual key for each local peer group."""
        for peer in self._groups(check_cancelled, include_peers=True):
            if peer == self.out.parent.parent:
                continue
            projected = _with_group_name(self.config, peer.name)
            inputs = _input_hash(projected, visual_only=self.snapshot["render_pipeline_version"] == 2)
            key = stable_config_hash(dict(self.snapshot, inputs=inputs))
            ref = self._lookup(key)
            if ref is not None:
                return peer, ref
        return None, None

    def field_sources(self, check_cancelled, *, include_peers):
        """Read published inputs locally. Never follow a stored directory path."""
        if not self.key:
            return
        groups = list(self._groups(check_cancelled, include_peers=include_peers))
        directory = cache_entry_dir(self.root, "render", self.source.fingerprint)
        if not groups or not directory.is_dir() or directory.is_symlink() or directory.is_junction():
            return
        indices = self.config.get("selected_sequence_indices")
        selection_digest = None
        for entry in directory.iterdir():
            check_cancelled()
            if not re.fullmatch("[0-9a-f]{64}", entry.name) or entry.is_symlink() or entry.is_junction():
                continue
            ref = self._lookup(entry.name, allow_partial=True)
            if not ref:
                continue
            for group in groups:
                if ref.get("group", group.name) != group.name:
                    continue
                check_cancelled()
                try:
                    src, manifest, meta, receipt = _original(self.out, ref, group_dir=group, allow_partial=True)
                    old = _original_config(src)
                    if group.name == "未分组" and (
                        old.get("require_fixed_legends") is not False
                        or old.get("comparison_group") != self.config["comparison_group"]
                    ):
                        continue
                    if old.get("output_selection") != manifest.get("outputSelection"):
                        continue
                    selective = self.snapshot["render_pipeline_version"] == 2
                    if selective != bool(old.get("output_selection")):
                        continue
                    candidate = dict(self.snapshot, inputs=_input_hash(old, visual_only=selective))
                    previous = old.get("selected_sequence_indices")
                    if previous != indices:
                        # Legacy jobs initialized the viewport on the first
                        # selected frame. Require a verified common basis.
                        basis = self.config.get("manual_view_basis")
                        if not (
                            selective and self.config.get("frame_mode") == old.get("frame_mode") == "manual"
                            and indices and previous and old.get("manual_view_basis") == basis
                            and (basis == MANUAL_VIEW_BASIS or indices[0] == previous[0])
                            and (
                                self.config["output_selection"]["animationFields"]
                                or (basis == MANUAL_VIEW_BASIS and indices[-1] == previous[-1])
                            )
                        ):
                            continue
                        if selection_digest is None:
                            selection_digest = selection_digest_reader(self.config, self.snapshot["files"])
                        candidate["files"] = {**self.snapshot["files"], SELECTED: selection_digest(previous)}
                    if stable_config_hash(candidate) != entry.name:
                        continue
                    _verify_group_origin(src, receipt, meta, old, self.source, original=old)
                    if old.get("unavailable_fields") != meta["unavailable_fields"]:
                        continue
                    yield src, manifest, meta, old
                    break
                except _INVALID:
                    continue

    def restore(self, check_cancelled, *, reuse_matching_groups=False):
        if self.key is None:
            return None
        check_cancelled()
        group_dir = None
        try:
            ref = self._lookup(self.key)
            legacy = ref is None and self.legacy_key is not None
            if legacy:
                ref = self._lookup(self.legacy_key)
            subset = ref is None and self.legacy_key is not None
            if subset:
                legacy = False
                ref = self._larger_original(check_cancelled)
            if ref is None and reuse_matching_groups:
                group_dir, ref = self._matching_group(check_cancelled)
                legacy = subset = False
        except _INVALID:
            return None
        if ref is None:
            return None
        with TemporaryDirectory(dir=self.out, prefix=".render-") as temp:
            stage = Path(temp)
            try:
                manifest, changed, different_data = _prepare(
                    stage, self.out, self.config, ref, check_cancelled, legacy=legacy, subset=subset,
                    group_dir=group_dir, source=self.source,
                )
            except _INVALID as error:
                self.log(f"无法复用原图，重新渲染：{error}")
                return None
            check_cancelled()
            # Publication failures are fatal. Do not render over a partial copy.
            for part in list(stage.iterdir()):
                if part.is_dir() or part.name in ("metadata.json", MANIFEST):
                    part.rename(self.out / part.name)
            hide_internal_result_json_files(self.out)
        if legacy:
            # An exact, fully validated v1 hit can seed the visual index.
            # It must point to the original batch, never to this new copy.
            self._store(ref)
        note = "仅调整 GIF 播放时间并逐帧校验" if changed else "图像逐文件校验通过"
        if subset:
            note += "，仅保留本次勾选的静图和动画"
        if different_data:
            note += "，数据按本次选择输出"
        if group_dir is not None:
            note += f"，来源对比组 {group_dir.name}"
        self.log(f"复用已发布云图，{note}，来源批次 {ref['batch']}")
        return manifest

    def converted_source(self, snapshot, check):
        """Find a direct conversion of this already verified original, never a copy."""
        key = stable_config_hash(snapshot)
        try:
            ref = load_json_cache(
                self.root, "png_conversion", self.source.fingerprint, self.version, key,
                source_identity=self.source, verify_snapshot=True, check_wait=check,
            )
            if not ref:
                return None
            batch = ref["batch"]
            if not _BATCH.fullmatch(batch) or batch == self.out.parent.name:
                return None
            src = self.out.parent.parent / batch / self.out.name
            if src.resolve(strict=True) != src or (src / INCOMPLETE_OUTPUT_MARKER).exists():
                return None
            member = _load_checked(src / GROUP_MEMBER_MANIFEST_NAME, ref["member"])
            meta = _load_checked(src / "metadata.json", ref["metadata"])
            receipt = meta["group_render_receipt"]
            if (
                member["kind"] != "comparison_group_member"
                or member["odb_path"] != str(self.source.path)
                or member["content_fingerprint"] != self.source.fingerprint
                or member["comparison_group"] != self.config["comparison_group"]
                or meta["comparison_group"] != self.config["comparison_group"]
                or receipt["request_id"] != ref["request"]
                or receipt["status"] != "succeeded"
                or receipt.get("method") not in ("partial", "assembled")
                or not any(
                    item.get("conversionKey") == key
                    and item.get("convertedPngs") == snapshot["count"]
                    and item["request_id"] == snapshot["originalRequest"]
                    and item["batch"] == snapshot["originalBatch"]
                    and item["group"] == snapshot["originalGroup"]
                    for item in receipt["sources"]
                )
            ):
                return None
            manifest = _load_checked(src / MANIFEST, member["render_manifest_sha256"])
            verify_render_manifest(
                src, expected_digest=member["render_manifest_sha256"],
                selection=manifest.get("outputSelection"), check_cancelled=check,
            )
            return src, manifest
        except _INVALID:
            # A moved or damaged conversion cannot invalidate the original.
            return None

    def remember_conversions(self, check):
        """Publish references only for PNGs actually converted in this request."""
        for snapshot in self.converted:
            check()
            try:
                ref = {
                    "batch": self.out.parent.name,
                    "request": self.config["render_request_id"],
                    "member": file_digest(self.out / GROUP_MEMBER_MANIFEST_NAME),
                    "metadata": file_digest(self.out / "metadata.json"),
                }
                save_json_cache(
                    self.root, "png_conversion", self.source.path, self.source.fingerprint,
                    self.version, ref, config_hash=stable_config_hash(snapshot),
                    config_snapshot=snapshot, source_identity=self.source, check_wait=check,
                )
            except _INVALID as error:
                self.log(f"底色转换索引无法更新：{error}")

    def remember(self, drawn=None):
        if self.key is None:
            return
        out = self.out
        try:
            ref = {
                "batch": out.parent.name,
                "group": out.parent.parent.name,
                "request": self.config["render_request_id"],
                "member": file_digest(out / GROUP_MEMBER_MANIFEST_NAME),
                "metadata": file_digest(out / "metadata.json"),
            }
            if drawn is not None:
                ref["drawn"] = drawn
            self._store(ref)
        except _INVALID as error:
            self.log(f"图像复用索引无法更新：{error}")

    def _store(self, ref):
        try:
            save_json_cache(
                self.root,
                "render",
                self.source.path,
                self.source.fingerprint,
                self.version,
                ref,
                config_hash=self.key,
                config_snapshot=self.snapshot,
                source_identity=self.source,
            )
        except _INVALID as error:
            # Optional index writes must not invalidate the published result.
            self.log(f"图像复用索引无法更新：{error}")
