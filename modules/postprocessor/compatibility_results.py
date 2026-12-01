"""Validate a complete compatibility batch before caching, publishing or serving it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

COMPATIBILITY_RESULT_STATUSES = frozenset(
    {"valid", "upgrade_required", "newer_release", "invalid", "missing", "empty"}
)


class CompatibilityResultError(RuntimeError):
    """The worker did not return a usable result for every requested ODB."""


def ordered_compatibility_rows(
    paths: Sequence[Path], report: Mapping[str, Any],
) -> list[dict[str, Any]]:
    if not isinstance(report, Mapping) or not isinstance(report.get("results"), list):
        raise CompatibilityResultError("兼容性报告缺少 results 数组")
    requested = {path: path for path in paths}
    by_path = {}
    for index, raw in enumerate(report["results"]):
        if not isinstance(raw, Mapping) or not isinstance(raw.get("path"), str) or not raw["path"]:
            raise CompatibilityResultError(f"兼容性结果第 {index} 项缺少 path")
        path = Path(raw["path"]).expanduser().resolve()
        if path not in requested or path in by_path:
            raise CompatibilityResultError(f"兼容性报告含未请求或重复的路径：{path}")
        if not isinstance(raw.get("status"), str) or raw["status"] not in COMPATIBILITY_RESULT_STATUSES:
            raise CompatibilityResultError(f"兼容性结果第 {index} 项状态无效")
        item = dict(raw, path=str(requested[path]))
        try:
            size = item.get("size_bytes", item.get("sizeBytes", 0))
            item["size_bytes"] = max(0, int(size or 0))
            steps = item.get("step_count", item.get("stepCount"))
            if steps is not None:
                item["step_count"] = max(0, int(steps))
        except (ValueError, TypeError, OverflowError) as error:
            raise CompatibilityResultError(f"兼容性结果第 {index} 项的文件大小或分析步数无效") from error
        by_path[path] = item
    missing = [str(path) for path in requested if path not in by_path]
    if missing:
        raise CompatibilityResultError("兼容性报告缺少请求的路径：" + "，".join(missing))
    return [by_path[path] for path in paths]
