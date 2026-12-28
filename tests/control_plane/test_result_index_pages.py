"""Compare SQL pages to the complete, ordered v1 catalog on a small fixture."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from contextlib import closing

import pytest

from modules.control_plane import results
from modules.control_plane.contracts import ApiProblem
from modules.postprocessor import result_index
from modules.postprocessor.result_assets import GROUP_MEMBER_MANIFEST_NAME
from modules.postprocessor.result_catalog import (
    SECTION_TABS,
    ResultRecord,
    classify_result,
    collect_shared_asset_records,
    index_diagnostic_record,
    result_section,
)


@pytest.fixture(scope="module")
def catalog(tmp_path_factory):
    root = tmp_path_factory.mktemp("分页")
    batch = root / "对比" / "批次"
    shared = root / "公共"
    shared.mkdir()
    for name in ("荷载2.csv", "荷载10.csv", "summary.xlsx", "说明.log"):
        (shared / name).touch()
    for member in ("桩_1%", "桩_1%0"):
        model = batch / member
        for sub in ("组2", "组10"):
            folder = model / sub
            folder.mkdir(parents=True)
            for name in ("轴力２.csv", "荷载2.csv", "荷载02.csv", "荷载10.csv", "Straße.png", "A_%.txt"):
                (folder / name).touch()
        (model / GROUP_MEMBER_MANIFEST_NAME).write_text(
            json.dumps({"shared_data_absolute_path": str(shared)}), encoding="utf-8",
        )

    def classify(path):
        return ResultRecord(path, "MESsung" if path.suffix == ".csv" else "",
                            "压缩 Straße" if path.suffix == ".png" else "", path.stem == "荷载2")

    result_index.build_result_index(batch, classify, result_section)
    with closing(sqlite3.connect(result_index.index_path(batch))) as db:
        db.execute("UPDATE records SET size=-1, mtime_ns=0, section='' WHERE name='荷载10.csv'")
        db.commit()
    return root, batch


def _reference(batch, scope, internal):
    with result_index.read_result_index(batch) as (metadata, _, rows):
        records = [
            ResultRecord(batch / row["relative_path"], row["use_case"], row["description"],
                         bool(row["recommended"]), row["section"], row["size"], row["mtime_ns"], row["error"])
            for row in rows if (batch / row["relative_path"]).is_relative_to(scope)
        ]
        shared = collect_shared_asset_records(scope)
        assert len(shared) == 4  # Both members point to the same public folder.
        records.extend(shared)
        if internal and scope == batch:
            records.append(index_diagnostic_record(result_index.index_path(batch), metadata))
        return records


def _request(root, batch, scope, **options):
    return {"schemaVersion": 1, "root": str(root), "timeDirectory": str(batch), "scope": str(scope), **options}


@pytest.mark.parametrize("field", ["default", "name", "path", "recommended", "description", "useCase", "size", "modified"])
@pytest.mark.parametrize("descending", [False, True])
def test_pages_match_v1_sort_across_index_shared_and_internal_rows(catalog, field, descending):
    root, batch = catalog
    expected = _reference(batch, batch, True)
    expected.sort(key=results._ResultSort(field, descending, batch).catalog_key)
    params = _request(root, batch, batch, includeInternal=True, sortBy=field, sortDescending=descending, limit=5)
    actual = []
    for offset in range(0, len(expected) + 5, 5):
        page = results.list_result_records(params | {"offset": offset})
        assert page["filteredCount"] == page["totalCount"] == len(expected)
        assert page["hasMore"] == (offset + 5 < len(expected))
        actual.extend(page["records"])
    assert actual == [results._record_payload(record, batch) for record in expected]
    assert len({row["path"] for row in actual}) == len(expected)


@pytest.mark.parametrize("filters", [
    {"query": " strASSE "}, {"query": "荷载"}, {"query": "_%"}, {"query": "A_%"},
    {"query": "组10", "section": "data", "useCase": " messung "},
    {"query": "压缩", "section": "plots"}, {"section": "common"},
    {"query": "ODB 公共数据"}, {"query": "组2", "useCase": "无此用途"},
])
def test_scope_literal_search_and_unfiltered_statistics(catalog, filters):
    root, batch = catalog
    scope = batch / "桩_1%"
    records = _reference(batch, scope, True)
    expected = []
    query = filters.get("query", "").strip().casefold()
    use_case = filters.get("useCase", "").strip().casefold()
    section = filters.get("section", "all")
    for record in records:
        if section == "common" and not record.recommended:
            continue
        if section not in ("common", "all", result_section(record)):
            continue
        if use_case and use_case != record.use_case.casefold():
            continue
        if query in "\n".join((record.path.name, str(record.path), record.use_case, record.description)).casefold():
            expected.append(record)
    expected.sort(key=results._ResultSort("path", True, scope).catalog_key)
    frequency = Counter(map(result_section, records))
    counts = {key: frequency[key] for key, _ in SECTION_TABS}
    counts.update(all=len(records), common=sum(r.recommended for r in records))
    params = _request(root, batch, scope, limit=3, sortBy="path", sortDescending=True, includeInternal=True, **filters)
    for offset in (0, 2, max(0, len(expected) - 1), 10**40):
        page = results.list_result_records(params | {"offset": offset})
        assert page["totalCount"] == len(records)
        assert page["filteredCount"] == len(expected)
        assert page["sectionCounts"] == counts
        assert set(page["useCases"]) == {r.use_case for r in records}
        assert page["records"] == [results._record_payload(r, scope) for r in expected[offset:offset + 3]]


def test_cache_does_not_bypass_validation_or_hide_replacements(tmp_path, monkeypatch):
    batch = tmp_path / "批次"
    model = batch / "模型"
    model.mkdir(parents=True)
    shared = tmp_path / "公共"
    shared.mkdir()
    (model / GROUP_MEMBER_MANIFEST_NAME).write_text(
        json.dumps({"shared_data_absolute_path": str(shared)}), encoding="utf-8",
    )
    first = model / "荷载.csv"
    first.touch()
    monkeypatch.setattr(result_index, "_utc_now", lambda: "fixed")
    result_index.build_result_index(batch, classify_result, result_section)
    database = result_index.index_path(batch)
    original_bytes = database.read_bytes()
    statements = []
    connect = result_index._connect

    def trace(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.set_trace_callback(statements.append)
        return db

    monkeypatch.setattr(result_index, "_connect", trace)
    params = _request(tmp_path, batch, model, limit=1, section="data")
    assert results.list_result_records(params)["filteredCount"] == 1
    (shared / "新文件.csv").write_bytes(b"data")
    page = results.list_result_records(params | {"offset": 1, "sortBy": "size"})
    assert page["filteredCount"] == 2
    assert page["records"][0]["name"] == "新文件.csv"
    for sort in ("name", "modified"):
        searched = results.list_result_records(params | {"section": "all", "query": "荷载", "sortBy": sort})
        assert searched["filteredCount"] == 1
    assert sum("SELECT COUNT(*) FROM (" in sql for sql in statements) == 1
    assert sum("GROUP BY" in sql for sql in statements) == 1
    assert sum("quick_check" in sql for sql in statements) == 4
    assert database.read_bytes() == original_bytes
    # Same count, directory identity and update timestamp, new generation.
    first.rename(model / "荷载.log")
    result_index.update_result_index_scopes(batch, [model], classify_result, result_section)
    assert results.list_result_records(params)["filteredCount"] == 1
    assert sum("GROUP BY" in sql for sql in statements) == 2
    (batch / "额外目录").mkdir()
    with pytest.raises(ApiProblem) as invalid:
        results.list_result_records(params)
    assert invalid.value.code == "RESULT_INDEX_INVALID"
    (batch / "额外目录").rmdir()
    with database.open("r+b") as handle:
        handle.write(b"corrupted")
    with pytest.raises(ApiProblem) as corrupt:
        results.list_result_records(params)
    assert corrupt.value.code == "RESULT_INDEX_INVALID"


def test_projection_stays_within_requested_page(tmp_path, monkeypatch):
    batch = tmp_path / "批次"
    batch.mkdir()
    for n in range(100):
        (batch / f"frame{n}.csv").touch()
    result_index.build_result_index(batch, classify_result, result_section)
    projected = []

    def project(*args, **kwargs):
        record = ResultRecord(*args, **kwargs)
        projected.append(record.path.name)
        return record

    monkeypatch.setattr(results, "ResultRecord", project)
    params = _request(tmp_path, batch, batch, limit=4)
    for offset in (0, 52, 98, 100):
        projected.clear()
        page = results.list_result_records(params | {"offset": offset})
        assert page["filteredCount"] == 100
        assert projected == [f"frame{n}.csv" for n in range(offset, min(offset + 4, 100))]


def test_default_casefold_ties_preserve_shared_collector_order(tmp_path, monkeypatch):
    batch = tmp_path / "批次"
    batch.mkdir()
    result_index.build_result_index(batch, classify_result, result_section)
    files = ["Straße.csv", "strasse.csv"]
    extra = [ResultRecord(tmp_path / name, "记录", "同名") for name in files]
    monkeypatch.setattr(results, "collect_shared_asset_records", lambda scope: list(extra))
    params = _request(tmp_path, batch, batch, limit=1)
    for offset, expected in enumerate(files):
        page = results.list_result_records(params | {"offset": offset})
        assert page["records"][0]["name"] == expected
