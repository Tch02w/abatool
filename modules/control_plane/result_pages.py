"""SQLite pagination over the published v1 result index and live shared files."""

from __future__ import annotations

import os
import sqlite3
import threading
from collections import OrderedDict
from dataclasses import dataclass, replace
from pathlib import Path

from modules.postprocessor.naming import natural_sort_key
from modules.postprocessor.result_catalog import ResultRecord, result_section
from modules.postprocessor.result_index import ResultIndexSnapshot


@dataclass(frozen=True)
class IndexCounts:
    sections: dict[str, int]
    recommended: int
    use_cases: frozenset[str]
    filtered: int


# Cache counts only. Shared references and the diagnostic record can change
# independently of the published database and are merged on every request.
_counts: OrderedDict[tuple, IndexCounts] = OrderedDict()
_counts_lock = threading.Lock()


def _remember(key: tuple, counts: IndexCounts) -> None:
    if key[0] is None or len(counts.sections) + len(counts.use_cases) > 512:
        return
    with _counts_lock:
        _counts[key] = counts
        _counts.move_to_end(key)
        if len(_counts) > 64:
            _counts.popitem(last=False)


def _scope_counts(db: sqlite3.Connection, source: str, params: dict) -> IndexCounts:
    sections: dict[str, int] = {}
    purposes: set[str] = set()
    recommended = 0
    rows = db.execute(
        f"""SELECT category, use_case, COUNT(*), SUM(recommended != 0)
            FROM ({source}) GROUP BY category, use_case""", params,
    )
    for category, use_case, count, common in rows:
        sections[category] = sections.get(category, 0) + count
        purposes.add(use_case)
        recommended += common
    return IndexCounts(sections, recommended, frozenset(purposes), sum(sections.values()))


def _index_counts(
    snapshot: ResultIndexSnapshot, scope: Path, source: str, predicate: str, params: dict,
) -> IndexCounts:
    base = snapshot.generation, scope
    section, use_case, query = params["section"], params["use_case"], params["query"]
    key = (*base, section, use_case, query)
    with _counts_lock:
        if key in _counts:
            _counts.move_to_end(key)
            return _counts[key]
        counts = _counts.get(base)
        if counts is not None:
            _counts.move_to_end(base)
    if counts is None:
        counts = _scope_counts(snapshot.connection, source, params)
        _remember(base, counts)
    if not use_case and not query:
        if section == "all":
            return counts
        matches = counts.recommended if section == "common" else counts.sections.get(section, 0)
        return replace(counts, filtered=matches)
    matches = snapshot.connection.execute(
        f"SELECT COUNT(*) FROM ({source}) WHERE {predicate}", params,
    ).fetchone()[0]
    result = replace(counts, filtered=matches)
    if len(query) + len(use_case) <= 512:
        _remember(key, result)
    return result


def _natural_blob(text: str) -> bytes:
    """Encode natural_sort_key once per row, avoiding Python calls per comparison."""
    key = bytearray()
    for kind, part in natural_sort_key(text):
        if kind == 0:
            # Length before digits gives numeric order even above SQLite's int64.
            digits = str(part).encode("ascii")
            key += b"\x01" + len(digits).to_bytes(4, "big") + digits
        else:
            # UTF-8 preserves code point order. File paths cannot contain NUL.
            key += b"\x02" + part.encode("utf-8") + b"\x00"
    return bytes(key)


def _order_sql(field: str, descending: bool, reverse: bool) -> str:
    """Match _ResultSort.catalog_key. A tail query reverses *all* tie breakers."""
    natural = "natural_key(name)"
    if field == "default":
        terms = [("recommended", True), ("fold(use_case)", False), (natural, False),
                 ("fold(full_path)", False)]
        # Only v1 cursor rows used the NOCASE tie breakers. Live files follow
        # them in collector order even when Unicode folding creates a tie.
        terms.append(("live", False))
        terms.extend((f"CASE WHEN live = 0 THEN {column} END COLLATE NOCASE", False)
                     for column in ("use_case", "name", "relative_path"))
    else:
        primary = {
            "recommended": "recommended",
            "useCase": "nullif(fold(use_case), '')",
            "description": "nullif(fold(description), '')",
            "name": natural,
            "path": "natural_key(display_path)",
            "size": "CASE WHEN size >= 0 THEN size END",
            "modified": "CASE WHEN mtime_ns > 0 THEN mtime_ns END",
        }[field]
        terms = [(primary, descending)]
        if field != "name":
            terms.append((natural, False))
        terms += [("name", False), ("fold(full_path)", False), ("full_path", False), ("live", False)]
    terms.append(("ordinal", False))
    nulls = "NULLS FIRST" if reverse else "NULLS LAST"
    return ", ".join(
        f"{expression} {'DESC' if desc != reverse else 'ASC'} {nulls}" for expression, desc in terms
    )


def _merge_live_files(db: sqlite3.Connection, scope: Path, extra: list[ResultRecord]) -> None:
    """Temporary rows use the same projection as the index. They never enter the on-disk database."""
    db.execute(
        """CREATE TEMP TABLE live_files (
           relative_path, name, use_case, description, recommended, category, size,
           mtime_ns, error, full_path, display_path, live, ordinal)"""
    )
    db.executemany(
        "INSERT INTO live_files VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ((str(record.path), record.path.name, record.use_case, record.description,
          int(record.recommended), result_section(record), record.size, record.mtime_ns, record.error,
          str(record.path), str(record.path.relative_to(scope) if record.path.is_relative_to(scope) else record.path),
          1, i) for i, record in enumerate(extra)),
    )


def select_index_page(
    snapshot: ResultIndexSnapshot, batch: Path, scope: Path, extra: list[ResultRecord], *,
    section: str, use_case: str, query: str, field: str, descending: bool, offset: int, limit: int,
) -> tuple[IndexCounts, list[sqlite3.Row]]:
    """Page a validated snapshot with prefiltered live files. Only SQL expressions are interpolated."""
    db = snapshot.connection
    db.create_function("fold", 1, str.casefold, deterministic=True)
    db.create_function("natural_key", 1, _natural_blob, deterministic=True)
    db.create_function("infer_section", 1, lambda p: result_section(ResultRecord(batch / p, "", "")),
                       deterministic=True)
    prefix = "" if batch == scope else str(scope.relative_to(batch)) + os.sep
    native_path = "relative_path"
    if os.altsep:
        native_path = "replace(relative_path, :altsep, :sep)"
    scope_filter = ""
    if prefix:
        db.create_function("path_case", 1, str.lower if os.name == "nt" else str, deterministic=True)
        scope_filter = f"WHERE instr(path_case({native_path}), path_case(:prefix)) = 1"
    params = {
        "section": section, "use_case": use_case, "query": query, "prefix": prefix,
        "base": str(batch) + os.sep, "sep": os.sep, "altsep": os.altsep,
    }
    source = f"""
        SELECT relative_path, name, use_case, description, recommended,
               coalesce(nullif(section, ''), infer_section(relative_path)) AS category,
               size, mtime_ns, error, :base || {native_path} AS full_path,
               substr({native_path}, length(:prefix) + 1) AS display_path,
               0 AS live, rowid AS ordinal
        FROM records {scope_filter}"""
    filters = []
    if section == "common":
        filters.append("recommended != 0")
    elif section != "all":
        filters.append("category = :section")
    if use_case:
        filters.append("fold(use_case) = :use_case")
    if query:
        filters.append(
            "instr(fold(name || char(10) || full_path || char(10) || use_case || char(10) || description), :query) > 0"
        )
    predicate = " AND ".join(filters) or "1"
    counts = _index_counts(snapshot, scope, source, predicate, params)
    remaining = counts.filtered + len(extra) - offset
    if remaining <= 0:
        return counts, []
    candidates = f"SELECT * FROM ({source}) WHERE {predicate}"
    if extra:
        _merge_live_files(db, scope, extra)
        candidates += " UNION ALL SELECT * FROM temp.live_files"
    reverse = remaining - limit < offset
    params["offset"] = max(0, remaining - limit) if reverse else offset
    params["limit"] = min(limit, remaining)
    order = _order_sql(field, descending, reverse)
    rows = db.execute(
        f"SELECT * FROM ({candidates}) ORDER BY {order} LIMIT :limit OFFSET :offset", params,
    ).fetchall()
    if reverse:
        rows.reverse()
    return counts, rows
