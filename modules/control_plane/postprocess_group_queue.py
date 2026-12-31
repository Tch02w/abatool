"""Durable FIFO of comparison groups. Abaqus work stays in the postprocess manager."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from modules.postprocessor.cache import abaqus_cache_version
from modules.postprocessor.numeric_integrity import file_digest
from modules.postprocessor.output_selection import (
    is_history_advice,
    missing_history_advice,
)
from modules.postprocessor.paths import APP_NAME
from modules.postprocessor.postprocess_execution import safe_folder_name
from modules.postprocessor.render_integrity import verify_render_manifest
from modules.postprocessor.result_assets import (
    ASSET_MANIFEST_NAME,
    GROUP_MEMBER_MANIFEST_NAME,
    INCOMPLETE_OUTPUT_MARKER,
    RESULT_LAYOUT_VERSION,
    numeric_asset_dir,
    numeric_asset_is_valid,
    resolve_group_member_asset,
)
from modules.postprocessor.source_identity import (
    capture_odb_identity,
    require_odb_identity,
)

from .contracts import ApiProblem, utc_now_text
from .operation_journal import OperationJournal
from .postprocessing import _client_request_id, _finite_number, _text, _validate_fields

KIND = "odb.postprocess.group-queue"
ACTIVE = {"queued", "running", "cancelling"}
CHILD_TERMINAL = {"succeeded", "failed", "cancelled"}
TERMINAL = CHILD_TERMINAL | {"partial"}
GROUP_STATES = ACTIVE | CHILD_TERMINAL | {"skipped", "interrupted"}
ACTIONS = {"append", "update-pending", "skip-pending", "cancel-current", "clear-pending", "stop",
           "resume", "acknowledge-interrupted"}
CHECKPOINT_INTERVAL = 15.0

# Worker output can contain paths, command lines and credentials. Persist only
# known categories, counts and the server's own time, never free-form log lines.
_LOG_LABELS = {
    "SCAN_START": "开始读取结构", "SCAN_DONE": "已读取模型结构", "SCAN_FINISHED": "结构读取结束",
    "CACHE_HIT": "命中缓存", "CACHE_MISS": "未命中缓存",
    "INDEX_SHARED_DATA": "已发布公共数值数据", "INDEX_INCREMENTAL": "已发布成员结果",
}
_CHILD_STATES = {
    "queued": "等待执行", "starting": "正在启动", "running": "运行中", "cancelling": "正在取消",
    "succeeded": "后处理完成", "failed": "后处理失败", "cancelled": "后处理已取消",
}


def _missing_history_hint(child, group, draft):
    # Match the worker diagnostic against this frozen request. Never copy
    # child errors (including the ODB name) into the durable group message.
    error = child.get("error")
    if child["status"] != "failed" or not isinstance(error, dict) or error.get("code") != "ODB_POSTPROCESS_FAILED":
        return None
    message = error.get("message")
    if not isinstance(message, str):
        return None
    name, separator, detail = message.rpartition(" · 预扫描失败 · ")
    if not separator or not any(Path(path).name == name for path in group["members"]):
        return None
    selected = (draft.get("outputSelection") or {}).get("data", [])
    return missing_history_advice(detail, selected)


def _child_summary(child):
    progress = child["progress"]
    phase = _CHILD_STATES[child["status"]]
    if child["status"] == "running":
        text = progress["phase"]
        if "预扫描" in text:
            phase = "预扫描"
        elif "校验" in text:
            phase = "校验分析步和提取集合"
        elif "提取" in text or "渲染" in text:
            phase = "提取与渲染"
    lines = child.get("logs") or []
    timestamps = child.get("logTimestamps") or []
    position = child.get("logOffset", 0) + len(lines)
    return {
        "phase": phase,
        "percent": progress["percent"],
        "logPosition": position,
        "lastLogAt": timestamps[-1] if lines and len(lines) == len(timestamps) else None,
        "logSummary": _LOG_LABELS.get(lines[-1].partition("|")[0], "工作进程输出") if lines else "",
    }


def _valid_summary(value):
    # History from older versions has no summary. An unreadable optional
    # diagnostic is not a reason to lose a valid queue or its shutdown guard.
    if not isinstance(value, dict) or set(value) != {"phase", "percent", "logPosition", "lastLogAt", "logSummary"}:
        return False
    when = value["lastLogAt"]
    if when is not None:
        if not isinstance(when, str) or len(when) != 24 or not when.endswith("Z"):
            return False
        try:
            datetime.fromisoformat(when)
        except ValueError:
            return False
    return (
        type(value["percent"]) is int and 0 <= value["percent"] <= 100
        and type(value["logPosition"]) is int and 0 <= value["logPosition"] < 2**63
        and value["phase"] in (*_CHILD_STATES.values(), "预扫描", "校验分析步和提取集合", "提取与渲染")
        and value["logSummary"] in (*_LOG_LABELS.values(), "", "工作进程输出")
    )


def _conflict(message):
    return ApiProblem(409, "POSTPROCESS_QUEUE_CONFLICT", message)


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _key(path):
    return os.path.normcase(str(path))


def _results(outputs=(), roots=()):
    files = list({_key(p): p for p in outputs}.values())
    return {"outputs": files, "resultRoots": list({_key(p): p for p in roots}.values()), "outputCount": len(files)}


def _snapshot(record):
    item = copy.deepcopy(record["snapshot"])
    for group in item["groups"]:
        draft = record["drafts"][group["groupId"]]
        if "soilSectionCoordinate" in draft:
            group["soilSectionCoordinate"] = draft["soilSectionCoordinate"]
        if group["status"] in ACTIVE | {"interrupted"}:
            group["run"] = copy.deepcopy(draft)
    return item


def _finish(item):
    states = {group["status"] for group in item["groups"]}
    if states == {"succeeded"}:
        status, phase = "succeeded", "全部分组已完成"
    elif any(group["result"]["outputs"] for group in item["groups"]):
        status, phase = "partial", "部分结果已发布，请查看各组状态"
    elif "failed" in states or "interrupted" in states:
        status, phase = "failed", "队列结束，没有可确认的结果"
    else:
        status, phase = "cancelled", "队列已取消或跳过"
    if status in {"failed", "partial"}:
        hints = {
            g["message"] for g in item["groups"]
            if g["status"] == "failed" and is_history_advice(g.get("message"))
        }
        if len(hints) == 1:
            phase += "。" + hints.pop()
        elif hints:
            phase += "。多个接触历程缺失，请查看各组详情。"
    item.update(status=status, phase=phase, currentGroupId="")


def _validate_record(record):
    item = record["snapshot"]
    if (item["kind"] != KIND or item["status"] not in ACTIVE | TERMINAL | {"suspended"}
            or not re.fullmatch("[0-9a-f]{32}", item["operationId"]) or not Path(item["root"]).is_absolute()
            or item["schemaVersion"] != 1 or type(item["version"]) is not int or item["version"] < 1
            or not item["groups"] or not isinstance(record["commands"], dict)
            or not re.fullmatch("[0-9a-f]{64}", record["signature"])):
        raise ValueError("分组队列记录无效")
    ids = set()
    running = []
    for group in item["groups"]:
        gid = group["groupId"]
        if (gid in ids or not re.fullmatch("[0-9a-f]{32}", gid) or group["status"] not in GROUP_STATES
                or not group["members"] or not all(Path(p).is_relative_to(item["root"]) and ".." not in Path(p).parts
                                                  for p in group["members"])):
            raise ValueError("分组条目无效")
        draft = record["drafts"][gid]
        if "soilSectionCoordinate" in draft and not _finite_number(draft["soilSectionCoordinate"]):
            raise ValueError("分组快照中的土体切面 Y 坐标无效")
        if (draft["root"] != item["root"] or draft["clientRequestId"] != "pgq:" + gid
                or len(draft["groups"]) != 1 or draft["groups"][0]["members"] != group["members"]
                or draft["groups"][0]["name"] != group["name"] or draft["groups"][0]["standalone"] != group["standalone"]
                or [job["path"] for job in draft["jobs"]] != group["members"]
                or set(record["sources"][gid]) != set(group["members"])):
            raise ValueError("分组快照与条目不一致")
        if not re.fullmatch(r"[0-9]{8}_[0-9]{6}_[0-9]{6}_[0-9a-f]{8}", group["batchId"]):
            raise ValueError("分组发布时间标识无效")
        expected = dict(_output_paths(group, Path(member)) for member in group["members"])
        outputs = list(map(Path, group["result"]["outputs"]))
        warnings = group.get("sharingWarnings", 0)
        if type(warnings) is not int or not 0 <= warnings <= len(outputs):
            raise ValueError("荷载分担缺项的成员数与发布回执不符")
        if (any(p not in expected for p in outputs)
                or _results(map(str, outputs), (str(expected[p]) for p in outputs)) != group["result"]):
            raise ValueError("分组发布路径与批次或来源不一致")
        if group["status"] in {"running", "cancelling"} or (
                group["status"] == "interrupted" and not group.get("acknowledged", False)):
            running.append(gid)
        ids.add(gid)
    if running != ([item["currentGroupId"]] if item["currentGroupId"] else []):
        raise ValueError("分组队列活动条目不一致")
    if item["result"] != _results((p for g in item["groups"] for p in g["result"]["outputs"]),
                                   (p for g in item["groups"] for p in g["result"]["resultRoots"])):
        raise ValueError("队列与各组发布回执不一致")


def _pin(source):
    return [source.size, source.mtime_ns, source.fingerprint, source.device, source.file_id]


def _same_source(current, saved):
    # Journals written before this change only persisted length, mtime and content sample.
    return saved == current or saved == current[:3]


def _verified_source(path, saved):
    source = capture_odb_identity(path)
    if not _same_source(_pin(source), saved):
        raise ValueError(f"原 ODB 文件、内容或修改时间已变化：{path}")
    return source


def _group_inputs(manager, payload):
    request = manager.parse_run_request(payload)
    plan = request.plan
    try:
        pins = {str(path): _pin(capture_odb_identity(path)) for path in plan.jobs}
    except (OSError, RuntimeError) as error:
        raise _conflict("无法读取所选 ODB") from error
    jobs = {_key(path): dict(raw, path=str(path)) for path, raw in zip(plan.jobs, payload["jobs"], strict=True)}
    inputs = {}
    for group, raw in zip(plan.groups, payload["groups"], strict=True):
        key = "odb:" + _key(group.members[0]) if group.standalone else "group:" + group.name.casefold()
        if key in inputs:
            raise ApiProblem(400, "DUPLICATE_POSTPROCESS_GROUP", "同一份请求中出现重复组")
        members = list(map(str, group.members))
        draft = dict(payload, root=str(plan.options.root), groups=[dict(raw, name=group.name, members=members)],
                     jobs=[jobs[_key(p)] for p in group.members])
        # Persist the effective double, including a configured default. The
        # server's defaults can change before dispatch or after a restart.
        if "soil_section_coordinate" in plan.options.settings:
            draft["soilSectionCoordinate"] = plan.options.settings["soil_section_coordinate"]
        inputs[key] = (draft, {p: pins[p] for p in members})
    return str(plan.options.root), inputs


def _output_paths(group, source):
    # result_root_for_odb also creates the directory. Recovery is read-only.
    root = source.parent / f"{APP_NAME}_Results"
    folder = "未分组" if group["standalone"] else safe_folder_name(group["name"])
    output = root / folder / (group["batchId"] + "_01") / safe_folder_name(source.stem)
    return output, root


def _member_output(record, group, source):
    output, root = _output_paths(group, source)
    if output.resolve() != output or (output / INCOMPLETE_OUTPUT_MARKER).exists():
        return None
    manifest = output / GROUP_MEMBER_MANIFEST_NAME
    if not manifest.is_file():
        return None
    data = json.loads(manifest.read_text(encoding="utf-8"))
    identity = _verified_source(source, record["sources"][group["groupId"]][str(source)])
    fingerprint = identity.fingerprint
    if (Path(data["odb_path"]) != source or data["kind"] != "comparison_group_member"
            or data["layout_version"] != RESULT_LAYOUT_VERSION or data["comparison_group"] != group["name"]
            or data["content_fingerprint"] != fingerprint):
        raise ValueError("已发布结果与原组或源 ODB 不一致")
    config_hash = data["numeric_config_hash"]
    if not isinstance(config_hash, str) or not re.fullmatch("[0-9a-f]{64}", config_hash):
        raise ValueError("原组数值配置标识无效")
    expected = numeric_asset_dir(root, source, fingerprint, config_hash, group["abaqusVersion"])
    legacy = numeric_asset_dir(root, source, fingerprint, config_hash)
    asset = resolve_group_member_asset(output)
    if (asset is None or asset.parent != expected.parent or asset.resolve() != asset
            or (asset != legacy and not re.fullmatch(re.escape(expected.name) + r"(-r[0-9a-f]{12})?", asset.name))
            or not numeric_asset_is_valid(asset, content_fingerprint=fingerprint,
                                          numeric_config_hash=config_hash, abaqus_version=group["abaqusVersion"],
                                          source_identity=identity if asset != legacy else None)):
        raise ValueError("原组引用的共享数值结果缺失或无效")
    if data.get("numeric_manifest_sha256") != file_digest(asset / ASSET_MANIFEST_NAME):
        raise ValueError("公共数值清单缺少摘要或已变化，请人工复核")
    allowed = {"frames", "frames_transparent", "animations", "contours", "contours_transparent"}
    for name in data["group_dependent_contents"]:
        child = output / name
        if name not in allowed or not child.is_dir() or child.resolve() != child:
            raise ValueError("原组声明的图像或动画目录无效")
    if not data.get("render_manifest_sha256"):
        raise ValueError("原组没有渲染清单摘要，请人工复核")
    draft = record.get("drafts", {}).get(group["groupId"], {})
    if "soilSectionCoordinate" in draft:
        # Numeric assets may legitimately be shared by different cuts. Verify
        # this attempt's member request instead, also on interrupted recovery.
        job = output / "job_config.json"
        if not job.is_file() or job.resolve() != job:
            raise ValueError("原组缺少本次土体切面记录")
        settings = json.loads(job.read_bytes())["settings"]
        coordinate = settings["soil_section_coordinate"]
        if not _finite_number(coordinate) or coordinate != draft["soilSectionCoordinate"]:
            raise ValueError("已发布结果的土体切面 Y 坐标与原组不一致")
    selection = draft.get("outputSelection")
    if selection is not None:
        from modules.postprocessor.output_selection import normalize_selection

        selection = normalize_selection(selection)
    expected_data = selection["data"] if selection and selection["data"] != ["FULL"] else None
    metadata = json.loads((asset / "metadata.json").read_bytes())
    if metadata.get("selected_data") != expected_data:
        raise ValueError("公共数据与原组所选变量不一致")
    verify_render_manifest(output, expected_digest=data["render_manifest_sha256"], selection=selection)
    require_odb_identity(source, identity)
    return str(output), str(root), bool(metadata.get("load_sharing_coverage", {}).get("incomplete"))


def _outputs_on_disk(record, group):
    """Use the exact frozen attempt's directories; never adopt a different batch's artifacts."""
    paths, roots, errors = [], [], []
    warnings = 0
    for member in group["members"]:
        try:
            verified = _member_output(record, group, Path(member))
            if verified:
                paths.append(verified[0])
                roots.append(verified[1])
                warnings += int(verified[2])
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            errors.append(f"{Path(member).name}：{error}")
    return _results(paths, roots), errors, warnings


class PostprocessGroupQueueManager:
    def __init__(self, postprocess_manager, journal_path):
        self._children = postprocess_manager
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        # Writers serialize commands and durable commits under _condition.
        # Readers take only this short lock. Published records are replaced,
        # never edited in place, so a poll can copy one after releasing it.
        self._publication = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="postprocess-group-queue")
        self._records = {}
        # Only this authenticated server can still receive a delayed POST from
        # its session. Existing queues and their durable receipts are immutable here.
        self._withdrawn_requests = {}
        self._futures = {}
        self._observations = {}
        self._journal = None
        self._storage_error = ""
        self._closed = False
        self._reserved = False
        try:
            self._journal = OperationJournal(journal_path, table="postprocess_group_queues", validator=_validate_record)
            for record in self._journal.load():
                item = record["snapshot"]
                for group in item["groups"]:
                    if not group.get("childOperationId") or not _valid_summary(group.get("childSummary")):
                        group.pop("childSummary", None)
                self._records[item["operationId"]] = record
                if item["status"] in ACTIVE:
                    for group in item["groups"]:
                        if group["status"] in {"running", "cancelling"}:
                            group["interruptedFrom"] = group["status"]
                            group["status"] = "interrupted"
                            group["message"] = "后台已重启，须核对原组输出"
                    item.update(status="suspended", phase="后台已重启，等待核对并继续")
                    self._save(record)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
            self._storage_error = str(error) or type(error).__name__

    def _available(self):
        if self._storage_error:
            raise ApiProblem(503, "POSTPROCESS_QUEUE_HISTORY_UNAVAILABLE", "队列记录不可用：" + self._storage_error)

    def _admit(self):
        self._available()
        if self._closed or self._reserved:
            raise ApiProblem(503, "CONTROL_PLANE_SHUTTING_DOWN", "控制面正在关闭")

    def _save(self, record):
        item = record["snapshot"]
        for group in item["groups"]:
            if summary := self._observations.get(group.get("childOperationId")):
                group["childSummary"] = summary
        item["version"] += 1
        item["updatedAt"] = utc_now_text()
        item["result"] = _results((p for g in item["groups"] for p in g["result"]["outputs"]),
                                  (p for g in item["groups"] for p in g["result"]["resultRoots"]))
        try:
            self._journal.save(record)
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError) as error:
            with self._publication:
                self._storage_error = str(error) or type(error).__name__
            self._available()
        with self._publication:
            self._records[item["operationId"]] = record

    def _checkpoint_child_locked(self, oid, gid, summary):
        # Only recovery needs these intermediate samples. Keep the visible
        # revision unchanged until the next command or state transition.
        saved = copy.deepcopy(self._record(oid))
        group = next(g for g in saved["snapshot"]["groups"] if g["groupId"] == gid)
        group["childSummary"] = summary
        try:
            self._journal.save(saved)
        except (OSError, sqlite3.Error):
            # A temporary writer conflict must not interrupt a child or
            # advance its status. _save still enforces every transition.
            pass

    def _record(self, oid):
        self._available()
        if oid not in self._records:
            raise ApiProblem(404, "POSTPROCESS_QUEUE_NOT_FOUND", "找不到指定分组队列")
        return self._records[oid]

    def get(self, operation_id):
        with self._publication:
            record = self._record(operation_id)
        return _snapshot(record)

    def get_if_changed(self, operation_id, after_version):
        with self._publication:
            record = self._record(operation_id)
        if after_version == record["snapshot"]["version"]:
            return None
        return _snapshot(record)

    def list_snapshots(self, *, active_only=False):
        with self._publication:
            self._available()
            records = list(self._records.values())
        return [_snapshot(r) for r in reversed(records)
                if not active_only or r["snapshot"]["status"] in ACTIVE]

    def withdraw_missing(self, payload):
        """Fence an unacknowledged creation without stopping or modifying a queue."""
        _validate_fields(payload, {"schemaVersion", "clientRequestId", "root", "operationId"})
        rid = _client_request_id(payload)
        root = _text(payload, "root")
        oid = _text(payload, "operationId", allow_empty=True)
        if not Path(root).is_absolute() or "\x00" in root or (oid and not re.fullmatch("[0-9a-f]{32}", oid)):
            raise ApiProblem(400, "INVALID_QUEUE_BOOKMARK", "分组队列恢复记录无效")
        try:
            key = _key(Path(root).resolve(strict=False))
        except (OSError, RuntimeError, ValueError) as error:
            raise _conflict("无法核对分组队列目录") from error
        with self._condition:
            self._admit()
            # Serialized with both checks in create(), including after ODB validation.
            for record in self._records.values():
                saved = record["snapshot"]
                if saved["clientRequestId"] == rid or saved["operationId"] == oid:
                    raise _conflict("已找到原队列记录，请刷新队列状态")
                if saved["status"] not in TERMINAL and _key(saved["root"]) == key:
                    raise _conflict("此工作区还有执行中或待核对的队列，已保留恢复记录")
            if self._withdrawn_requests.setdefault(rid, (key, oid)) != (key, oid):
                raise _conflict("原请求对应的恢复记录不一致")
            return {"schemaVersion": 1, "clientRequestId": rid, "root": root, "operationId": oid,
                    "withdrawn": True}

    def _existing(self, rid, signature):
        self._admit()
        if rid in self._withdrawn_requests:
            raise _conflict("该请求已在当前后台撤回，请核对工作区后使用新的请求编号")
        for record in self._records.values():
            if record["snapshot"]["clientRequestId"] == rid:
                if record["signature"] != signature:
                    raise _conflict("请求编号已用于其他队列")
                return _snapshot(record)
        return None

    def create(self, payload):
        rid, signature = _client_request_id(payload), _digest(payload)
        with self._condition:
            existing = self._existing(rid, signature)
            if existing:
                return existing
        root, inputs = _group_inputs(self._children, payload)
        with self._condition:
            existing = self._existing(rid, signature)
            if existing:
                return existing
            if any(r["snapshot"]["status"] not in TERMINAL and _key(r["snapshot"]["root"]) == _key(root)
                   for r in self._records.values()):
                raise _conflict("此工作区已有执行中或待核对的队列，请在原队列追加")
            oid = uuid4().hex
            item = {
                "schemaVersion": 1, "operationId": oid, "kind": KIND, "clientRequestId": rid,
                "root": root, "status": "queued", "version": 0, "phase": "已入队",
                "currentGroupId": "", "groups": [], "result": _results(), "createdAt": utc_now_text(),
            }
            record = {"snapshot": item, "signature": signature, "commands": {}, "drafts": {}, "sources": {}}
            self._edit_groups(record, inputs, update=False)
            self._save(record)
            self._start(oid)
            return _snapshot(record)

    def _start(self, oid):
        future = self._executor.submit(self._run, oid)
        self._futures[oid] = future
        future.add_done_callback(lambda done: self._worker_done(oid, done))

    def _worker_done(self, oid, future):
        with self._condition:
            if self._futures.get(oid) is future:
                self._futures.pop(oid)
            if not future.cancelled() and future.exception() and not self._storage_error:
                record = copy.deepcopy(self._record(oid))
                item = record["snapshot"]
                for group in item["groups"]:
                    if group["groupId"] == item["currentGroupId"]:
                        group.update(interruptedFrom=group["status"], status="interrupted", message="调度异常，等待核对")
                item.update(status="suspended", phase=f"调度异常，等待核对：{future.exception()}")
                self._save(record)
            self._condition.notify_all()

    @staticmethod
    def _edit_groups(record, inputs, *, update):
        groups = record["snapshot"]["groups"]
        live = {g["groupKey"]: g for g in groups if g["status"] in ACTIVE}
        for key, (draft, pins) in inputs.items():
            raw = draft["groups"][0]
            if update:
                row = live.get(key)
                if row is None or row["status"] != "queued":
                    raise _conflict("只能更新仍在排队的对比组，请刷新")
                gid = row["groupId"]
                # An edit replaces the submitted settings, but must never silently
                # authorize a replacement model at a previously frozen path.
                original = {_key(path): pin for path, pin in record["sources"][gid].items()}
                for path, pin in pins.items():
                    saved = original.get(_key(path))
                    if saved is not None and not _same_source(pin, saved):
                        raise _conflict(f"等待组的 ODB 已变化，请重新读取并入队：{path}")
                row.update(name=raw["name"], members=raw["members"])
            elif key in live:
                continue
            else:
                gid = uuid4().hex
                row = {
                    "groupId": gid, "groupKey": key, "name": raw["name"], "members": raw["members"],
                    "standalone": raw["standalone"], "status": "queued", "childOperationId": "", "message": "等待执行",
                    "batchId": datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f_") + gid[:8], "result": _results(),
                }
                groups.append(row)
            record["drafts"][gid] = dict(draft, clientRequestId="pgq:" + gid)
            record["sources"][gid] = pins

    def command(self, operation_id, action, payload):
        if action not in ACTIONS:
            raise ApiProblem(400, "INVALID_POSTPROCESS_QUEUE_ACTION", "未知的队列操作")
        fields = {"schemaVersion", "clientRequestId", "expectedVersion"}
        if action in {"append", "update-pending"}:
            fields.add("run")
        if action in {"skip-pending", "cancel-current", "acknowledge-interrupted"}:
            fields.add("expectedGroupId")
        _validate_fields(payload, fields)
        rid, digest = _client_request_id(payload), _digest([action, payload])
        with self._condition:
            record, replay = self._command_record(operation_id, rid, digest, payload["expectedVersion"])
            if replay:
                return _snapshot(record)
            record = copy.deepcopy(record)
        self._apply_command(record, action, payload)
        with self._condition:
            latest, replay = self._command_record(operation_id, rid, digest, payload["expectedVersion"])
            if replay:
                return _snapshot(latest)
            record["commands"][rid] = digest
            self._save(record)
            if action == "resume":
                self._start(operation_id)
            self._condition.notify_all()
            return _snapshot(record)

    def _command_record(self, oid, rid, digest, version):
        self._admit()
        record = self._record(oid)
        if rid in record["commands"]:
            if record["commands"][rid] != digest:
                raise _conflict("命令编号已用于不同操作")
            return record, True
        if type(version) is not int or version != record["snapshot"]["version"]:
            raise _conflict("队列已变化，请刷新后重试")
        return record, False

    def _apply_command(self, record, action, payload):
        item = record["snapshot"]
        state = item["status"]
        if state in TERMINAL or (state == "cancelling" and action != "stop"):
            raise _conflict("此队列已结束或正在停止")
        if ((state == "suspended" and action not in {"stop", "resume", "acknowledge-interrupted"})
                or (action in {"resume", "acknowledge-interrupted"} and state != "suspended")):
            raise _conflict("挂起队列需要先核对并继续")
        if action in {"append", "update-pending"}:
            if not isinstance(payload["run"], dict):
                raise ApiProblem(400, "INVALID_POSTPROCESS_GROUP", "缺少有效的运行计划")
            root, inputs = _group_inputs(self._children, payload["run"])
            if _key(root) != _key(item["root"]):
                raise _conflict("不能向同一队列添加其他工程目录")
            self._edit_groups(record, inputs, update=action == "update-pending")
        elif action in {"cancel-current", "skip-pending"}:
            target = next((g for g in item["groups"] if g["groupId"] == payload["expectedGroupId"]), None)
            if target is None or target["status"] != ("running" if action == "cancel-current" else "queued"):
                raise _conflict("目标组的状态已改变，请刷新")
            if action == "cancel-current":
                target.update(status="cancelling", message="等待当前组安全结束")
            else:
                target.update(status="skipped", message="已跳过待运行组")
        elif action in {"clear-pending", "stop"}:
            self._clear(record, stop=action == "stop")
        elif action == "acknowledge-interrupted":
            gid = payload["expectedGroupId"]
            if not gid or gid != item["currentGroupId"]:
                raise _conflict("待核对的中断组已变化")
            group = next(g for g in item["groups"] if g["groupId"] == gid)
            result, errors, warnings = _outputs_on_disk(record, group)
            group["sharingWarnings"] = warnings
            if not errors and result["outputCount"] == len(group["members"]):
                state = "cancelled" if group.get("interruptedFrom") == "cancelling" else "succeeded"
                group.update(status=state, result=result, message="已人工确认原进程结束并核对全部成员产物")
            else:
                group.update(acknowledged=True, result=result, message="已人工确认原进程结束，保留中断记录"
                             + ("；" + "；".join(errors) if errors else ""))
            item.update(currentGroupId="", phase="已确认原进程结束，可继续待办或结束队列")
        else:
            self._resume(record)

    @staticmethod
    def _clear(record, *, stop):
        item = record["snapshot"]
        for group in item["groups"]:
            if group["status"] == "queued":
                group.update(status="cancelled", message="已从待办队列清除")
            elif stop and group["status"] == "running":
                group.update(status="cancelling", message="等待当前组安全结束")
        if stop:
            if item["status"] == "suspended" and item["currentGroupId"]:
                raise _conflict("后台重启前已有组开始执行，请先核实该组的实际状态")
            item.update(status="cancelling", phase="已请求停止整批")
        if not item["currentGroupId"] and not any(g["status"] == "queued" for g in item["groups"]):
            _finish(item)

    def cancel(self, operation_id):
        with self._condition:
            record = copy.deepcopy(self._record(operation_id))
            if record["snapshot"]["status"] in ACTIVE:
                self._clear(record, stop=True)
                self._save(record)
                self._condition.notify_all()
            return _snapshot(record)

    def _resume(self, record):
        item = record["snapshot"]
        for group in item["groups"]:
            if group["status"] == "queued":
                # Recheck each input at dispatch so one invalid ODB does not block other groups.
                continue
            outputs, errors, warnings = _outputs_on_disk(record, group)
            group["sharingWarnings"] = warnings
            if group["status"] in {"interrupted", "succeeded"} and not group.get("acknowledged"):
                if outputs["outputCount"] != len(group["members"]):
                    errors.append("未能确认全部成员已发布")
                if errors and group["status"] == "interrupted":
                    raise _conflict(f"未能恢复 {group['name']}：{'；'.join(errors)}。不会再提交原组")
                if errors:
                    group.update(status="failed", message="；".join(errors))
                elif group.get("interruptedFrom") == "cancelling":
                    group.update(status="cancelled", message="已核对取消前发布的全部成员")
                else:
                    group.update(status="succeeded", message="已核对原批次发布的全部成员")
            group["result"] = outputs
        item.update(status="queued", currentGroupId="", phase="已核对，等待继续")

    @staticmethod
    def _verify_sources(record, group):
        pins = record["sources"][group["groupId"]]
        return {Path(p): _verified_source(Path(p), pins[p]) for p in group["members"]}

    def _run(self, oid):
        while True:
            with self._condition:
                record = copy.deepcopy(self._record(oid))
                item = record["snapshot"]
                if item["status"] in TERMINAL | {"suspended"}:
                    return
                group = next((g for g in item["groups"] if g["status"] == "queued"), None)
                if group is None:
                    _finish(item)
                    self._save(record)
                    return
                gid = group["groupId"]
                draft, sources = record["drafts"][gid], record["sources"][gid]
            try:
                identities = self._verify_sources(record, group)
                parsed = self._children.parse_run_request(draft)
                problem = ""
            except (ApiProblem, OSError, ValueError, RuntimeError) as error:
                problem = f"启动前校验未通过：{error}"
            with self._condition:
                record = copy.deepcopy(self._record(oid))
                item = record["snapshot"]
                group = next(g for g in item["groups"] if g["groupId"] == gid)
                if group["status"] != "queued" or draft != record["drafts"][gid] or sources != record["sources"][gid]:
                    continue
                if problem:
                    group.update(status="failed", message=problem)
                    self._save(record)
                    continue
                # Commit intent before crossing into the child manager. Recovery never
                # creates a fresh child for an intent recorded as running.
                item.update(status="running", phase="正在处理 " + group["name"], currentGroupId=gid)
                group.update(status="running", abaqusVersion=abaqus_cache_version(dict(parsed.plan.options.settings)),
                             message="已冻结当前参数")
                self._save(record)
                try:
                    request = replace(parsed, plan=replace(parsed.plan, batch_id=group["batchId"],
                                                           source_identities=identities))
                    child = self._children.create_run(request)
                except ApiProblem as error:
                    record = copy.deepcopy(record)
                    item = record["snapshot"]
                    next(g for g in item["groups"] if g["groupId"] == gid).update(status="failed", message=str(error))
                    item["currentGroupId"] = ""
                    self._save(record)
                    continue
                except (OSError, RuntimeError, ValueError) as error:
                    record = copy.deepcopy(record)
                    item = record["snapshot"]
                    group = next(g for g in item["groups"] if g["groupId"] == gid)
                    group.update(status="interrupted", interruptedFrom="running", message=f"子任务提交结果未确认：{error}")
                    item.update(status="suspended", phase="请核对子任务是否已执行")
                    self._save(record)
                    return
                child_id = child["operationId"]
                record = copy.deepcopy(record)
                group = next(g for g in record["snapshot"]["groups"] if g["groupId"] == gid)
                group.update(childOperationId=child_id, childSummary=_child_summary(child))
                self._save(record)
            try:
                self._wait_for_child(oid, gid, child_id)
            finally:
                with self._condition:
                    self._observations.pop(child_id, None)

    def _wait_for_child(self, oid, gid, child_id):
        cancel_sent = False
        last_saved = None
        next_save = time.monotonic() + CHECKPOINT_INTERVAL
        while True:
            with self._condition:
                record = self._record(oid)
                group = next(g for g in record["snapshot"]["groups"] if g["groupId"] == gid)
                cancel = group["status"] == "cancelling" and not cancel_sent
            try:
                if cancel_sent:
                    # Wait without holding the queue lock. Only a fresh child snapshot
                    # and disk checks can establish completion after the wake-up.
                    self._children.wait_for_terminal(child_id, timeout=.2)
                child = self._children.cancel(child_id) if cancel else self._children.get(child_id)
            except (ApiProblem, OSError, RuntimeError):
                with self._condition:
                    record = copy.deepcopy(self._record(oid))
                    item = record["snapshot"]
                    group = next(g for g in item["groups"] if g["groupId"] == gid)
                    group.update(interruptedFrom=group["status"], status="interrupted",
                                 message="未能核实原子任务状态，请核对原进程和结果目录")
                    item.update(status="suspended", phase="等待核实原子任务")
                    self._save(record)
                return
            cancel_sent |= cancel
            summary = _child_summary(child)
            if child["status"] not in CHILD_TERMINAL:
                now = time.monotonic()
                with self._condition:
                    self._observations[child_id] = summary
                    if last_saved != summary and (now >= next_save or (last_saved is None and summary["logPosition"])):
                        self._checkpoint_child_locked(oid, gid, summary)
                        last_saved = summary
                        next_save = now + CHECKPOINT_INTERVAL
                    if not cancel_sent:
                        # A cancellation can arrive while get() runs outside this lock.
                        latest = self._record(oid)["snapshot"]
                        if not any(g["groupId"] == gid and g["status"] == "cancelling" for g in latest["groups"]):
                            self._condition.wait(timeout=.2)
                continue
            result = child.get("result") or {}
            state = child["status"]
            message = _missing_history_hint(child, group, record["drafts"][gid]) or summary["phase"]
            published, errors, warnings = _outputs_on_disk(record, group)
            if errors:
                state, message = "failed", "；".join(errors)
            elif state == "succeeded" and (published["outputCount"] != len(group["members"])
                    or set(published["outputs"]) != set(result.get("outputs", []))):
                state, message = "failed", "子任务回执与已发布的实际成员目录不一致"
            with self._condition:
                record = copy.deepcopy(self._record(oid))
                group = next(g for g in record["snapshot"]["groups"] if g["groupId"] == gid)
                self._observations[child_id] = summary
                group.update(status=state, message=message, result=published, sharingWarnings=warnings)
                # Publish the last group and its queue outcome in one durable revision.
                # Otherwise a poll can see an empty running queue until the next save.
                item = record["snapshot"]
                if any(g["status"] == "queued" for g in item["groups"]):
                    item.update(currentGroupId="", phase="正在准备下一组")
                else:
                    _finish(item)
                self._save(record)
                return

    def prepare_shutdown(self, *, reserve=True):
        with self._condition:
            if self._storage_error:
                return {"schemaVersion": 1, "safeToStop": False, "operations": [
                    {"kind": KIND, "operationId": "history", "status": "unavailable", "phase": "无法核实队列历史"}
                ]}
            active = self.list_snapshots(active_only=True)
            safe = not active and all(f.done() for f in self._futures.values())
            if safe and reserve:
                self._reserved = True
            return {"schemaVersion": 1, "safeToStop": safe, "operations": active}

    def close(self):
        with self._condition:
            if self._closed:
                return
            self._closed = True
            if not self._storage_error:
                for r in self.list_snapshots(active_only=True):
                    self.cancel(r["operationId"])
            self._condition.notify_all()
        self._executor.shutdown(wait=True)
        if self._journal is not None:
            self._journal.close()
