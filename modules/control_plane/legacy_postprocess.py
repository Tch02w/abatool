"""Read the matching PySide project without opening models or updating its settings."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

from modules.postprocessor.naming import natural_sort_key
from modules.postprocessor.paths import state_file

from .contracts import ApiProblem
from .postprocessing import parse_legend_overrides


def _object(value: Any, name: str) -> dict:
    if not isinstance(value, dict):
        raise TypeError(f"{name} 应为对象")
    return value


def _list(value: Any, name: str) -> list:
    if not isinstance(value, list):
        raise TypeError(f"{name} 应为列表")
    return value


def _flag(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{name} 应为布尔值")
    return value


def _model_path(root: Path, value: Any) -> Path:
    if not isinstance(value, str) or not value or "\0" in value:
        raise ValueError("旧配置包含空或无效的模型路径")
    path = Path(os.path.normpath(value))
    if not path.is_absolute() or not path.is_relative_to(root) or path.suffix.casefold() != ".odb":
        raise ValueError(f"模型路径不属于本工程或不是 ODB：{value}")
    return path


_TEXT_FIELDS = {
    "start_step": "startStep", "end_step": "endStep", "manual_frames": "manualSequenceExpression",
    "load_set": "loadSet", "pile_type": "pileType", "pile_display": "pileDisplaySet",
    "concrete": "pileConcreteSet", "steel": "pileSteelSet", "soil": "soilSet",
    "rebar": "rebarSet", "material": "longitudinalMaterial",
}
_FRAME_MODES = {"关键帧（自动）": "auto", "手动选择": "manual", "全部帧": "all"}
_DIRECTIONS = {"X方向": "1", "Z方向": "3", "XZ方向": "1+3"}


def _parameters(config: dict) -> dict[str, str | None]:
    inputs: dict[str, str | None] = {}
    for old, new in _TEXT_FIELDS.items():
        if old in config:
            if not isinstance(config[old], str):
                raise ValueError(f"模型参数 {old} 应为文本")
            inputs[new] = config[old]
    # An old empty-set combo could select the global element set automatically.
    if (inputs.get("rebarSet") or "").strip().upper() == "ALL ELEMENTS":
        inputs["rebarSet"] = None
    if "frame_mode" in config:
        mode = config["frame_mode"]
        if not isinstance(mode, str):
            raise ValueError("提取帧方式应为文本")
        inputs["frameMode"] = _FRAME_MODES.get(mode, mode)
    if "direction" in config or "direction_manual" in config:
        direction = config.get("direction", "")
        if not isinstance(direction, str):
            raise ValueError("加载方向应为文本")
        manual = _flag(config.get("direction_manual", False), "direction_manual")
        inputs["loadDirection"] = _DIRECTIONS.get(direction, direction) if manual else None
    if "diameter" in config or "diameter_manual" in config:
        manual = _flag(config.get("diameter_manual", False), "diameter_manual")
        if manual:
            diameter = config.get("diameter")
            if type(diameter) not in (int, float) or not math.isfinite(diameter):
                raise ValueError("手动纵筋直径应为有限数字")
            inputs["rebarDiameterMm"] = str(diameter)
        else:
            inputs["rebarDiameterMm"] = None
    if "prefracture" in config:
        frame = config["prefracture"]
        if type(frame) is not int or not -2**31 <= frame < 2**31:
            raise ValueError("断裂前帧序号应为整数")
        inputs["prefractureSequenceIndex"] = str(frame)
    return inputs


def _output(state: dict) -> dict:
    fields = {
        "parallel_odb_workers": ("parallelWorkers", int), "image_size_unit": ("imageUnit", str),
        "image_width_px": ("imageWidth", int), "image_height_px": ("imageHeight", int),
        "image_width": ("imageWidth", int), "image_height": ("imageHeight", int),
        "export_white_background_png": ("whiteBackground", bool),
        "export_transparent_background_png": ("transparentBackground", bool),
        "rebar_method": ("rebarMethod", str), "expected_longitudinal_rebar_count": ("expectedRebarCount", int),
        "rebar_cut_tolerance_mm": ("rebarTolerance", float),
    }
    output = {}
    for old, (new, kind) in fields.items():
        if old not in state:
            continue
        value = state[old]
        if kind is float:
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError(f"输出设置 {old} 应为有限数字")
            value = float(value)
        elif type(value) is not kind:
            raise ValueError(f"输出设置 {old} 的值无效")
        output[new] = value
    if output.get("whiteBackground") is False and output.get("transparentBackground") is False:
        output["whiteBackground"] = True
    if "imageUnit" not in output and ("imageWidth" in output or "imageHeight" in output):
        output["imageUnit"] = "px"
    return output


def read_legacy_workspace(root: Path, *, allow_literal_names: bool = True) -> tuple[dict | None, str | None]:
    """Return one project or a non-fatal discovery warning. No parent directories are created."""
    try:
        source = state_file(create_parent=False)
        try:
            with source.open(encoding="utf-8-sig") as stream:
                state = _object(json.load(stream), "project_state.json")
        except FileNotFoundError:
            return None, None
        folders = _object(state.get("folders", {}), "folders")
        matches = [value for key, value in folders.items() if Path(os.path.normpath(key)) == root]
        if not matches:
            return None, None
        if len(matches) != 1 or state.get("version", 1) != 1:
            raise ValueError("存在重复的工程目录或无法识别的配置版本")
        project = _object(matches[0], "工程配置")
        catalog = _object(project.get("groups", {}), "groups")
        order = _list(project.get("group_order", []), "group_order")
        if any(not isinstance(key, str) for key in order):
            raise ValueError("组顺序包含无效编号")
        groups = []
        names = set()
        for key in dict.fromkeys([*(key for key in order if key in catalog), *catalog]):
            group = _object(catalog[key], "分组")
            name = group.get("name", "未命名组")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("旧版对比组名称不能为空")
            if not allow_literal_names and (";" in name or "；" in name):
                raise ValueError(f"请更新 WinUI 以读取含分号的完整组名“{name}”")
            name = name.strip()
            if name.casefold() in names:
                raise ValueError(f"组名“{name}”重复，请先在旧版重命名")
            names.add(name.casefold())
            members = dict.fromkeys(_model_path(root, p) for p in _list(group.get("members", []), "members"))
            ordered = sorted(members, key=lambda path: natural_sort_key(path.name))
            groups.append({"name": name, "members": [str(path) for path in ordered],
                           "legendOverrides": parse_legend_overrides(group.get("legend_overrides", {}))})
        rows = []
        paths = set()
        for key, value in _object(project.get("odb_configs", {}), "odb_configs").items():
            path = _model_path(root, key)
            if path in paths:
                raise ValueError(f"同一模型存在多份参数：{path}")
            paths.add(path)
            config = _object(value, str(path))
            rows.append({"path": str(path), "selected": _flag(config.get("enabled", True), "enabled"),
                         "parameters": _parameters(config)})
        return {"root": str(root), "groups": groups, "rows": rows, "output": _output(state)}, None
    except (OSError, TypeError, ValueError, OverflowError, RecursionError, ApiProblem) as error:
        return None, f"未能导入旧版 project_state.json：{error}"
