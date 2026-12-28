"""Deep-page reuse must preserve full parsing, file checks and response isolation."""
from __future__ import annotations

import csv
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import pytest
from openpyxl import Workbook

from modules.control_plane import results
from modules.control_plane.result_preview_cache import TablePreviewCache
from tests.control_plane.test_api import json_response, running_control_plane
from tests.control_plane.test_results_api import _post


def request(path, size=3):
    return {"root": str(path.parent), "path": str(path), "maxRows": size, "schemaVersion": 1}


def data_csv(path, count=17, encoding="utf-8-sig"):
    with path.open("w", encoding=encoding, newline="") as stream:
        rows = csv.writer(stream)
        rows.writerow(["编号", "荷载"])
        for i in range(count):
            rows.writerow([str(i), f'工况 "{i}"\r\n力，{i}'])
    return path


def test_http_previous_three_and_last_do_not_parse_again(tmp_path, monkeypatch):
    path = data_csv(tmp_path / "试验.csv")
    query = request(path)
    revision = results.preview_result(query)["fileRevision"]
    references = [results.preview_result(query | {"fileRevision": revision, "rowOffset": i}) for i in (6, 9, 12, 15)]
    calls = []
    original = results.read_csv_page

    def spy(*args, **kwargs):
        calls.append(args[2])
        return original(*args, **kwargs)

    monkeypatch.setattr(results, "read_csv_page", spy)
    with running_control_plane(tmp_path / "profile") as runtime:
        def read(**opts):
            response = _post(runtime, "/api/v1/result-previews", query | opts)
            assert response[0] == 200
            return json_response(response)

        query["fileRevision"] = read()["fileRevision"]
        assert read(lastPage=True) == references[-1]
        for expected in reversed(references):
            assert read(rowOffset=expected["rowOffset"]) == expected
        assert read(lastPage=True) == references[-1]
        assert calls == [0, None]
        assert read(rowOffset=3)["rows"][0][0] == "3"
        assert read(rowOffset=0)["rows"][0][0] == "0"
        assert calls == [0, None, 3, 0]


def test_new_file_selection_discards_prior_pages_even_with_same_metadata(tmp_path, monkeypatch):
    path = data_csv(tmp_path / "data.csv")
    cache = TablePreviewCache()
    monkeypatch.setattr(results, "_preview_revision", lambda *args: "same-file-revision")
    query = request(path)
    target = query | {"fileRevision": "same-file-revision", "lastPage": True}
    assert results.preview_result(target, cache=cache)["rows"][-1][0] == "16"
    path.write_bytes(path.read_bytes().replace(b"16,", b"99,"))
    results.preview_result(query, cache=cache)
    assert results.preview_result(target, cache=cache)["rows"][-1][0] == "99"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "utf-32", "gb18030"])
def test_cached_csv_matches_offset_reader_and_independent_responses(tmp_path, encoding):
    path = data_csv(tmp_path / "曲线.csv", 18, encoding)
    query = request(path)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    last = results.preview_result(query | {"lastPage": True}, cache=cache)
    assert last["rowOffset"] == 15 and len(last["rows"]) == 3
    last["rows"][0][0] = "modified"
    last["headers"].clear()
    for i in (15, 12, 9, 6, 3, 0):
        args = query | {"rowOffset": i}
        assert results.preview_result(args, cache=cache) == results.preview_result(args)
    assert results.preview_result(query | {"maxRows": 4, "lastPage": True}, cache=cache)["rowOffset"] == 16


def test_late_gb_fallback_does_not_replace_a_utf8_compatible_prefix(tmp_path):
    path = tmp_path / "encoded.csv"
    prefix = "a\n0\n1\n2\n3\n中文\n5\n".encode()
    path.write_bytes(prefix + "中文\n".encode("gb18030"))
    query = request(path, 2)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    results.preview_result(query | {"lastPage": True}, cache=cache)
    assert results.preview_result(query | {"rowOffset": 2}, cache=cache) == results.preview_result(query | {"rowOffset": 2})


def test_xlsx_sheets_and_page_sizes_do_not_share_rows(tmp_path, monkeypatch):
    path = tmp_path / "data.xlsx"
    book = Workbook()
    book.active.title = "甲"
    book.create_sheet("乙")
    for sheet in book:
        for index in range(1, 18):
            sheet.append([sheet.title, index])
    book.save(path)
    query = request(path)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    for name in ("甲", "乙"):
        last = results.preview_result(query | {"worksheet": name, "lastPage": True}, cache=cache)
        assert last["rows"] == [[name, "16"], [name, "17"]]
    assert results.preview_result(query | {"worksheet": "甲", "maxRows": 2, "lastPage": True}, cache=cache)["rowOffset"] == 16
    with pytest.raises(results.ApiProblem, match="工作表"):
        results.preview_result(query | {"worksheet": "丙", "lastPage": True}, cache=cache)
    monkeypatch.setattr(results, "read_workbook_preview", lambda *a, **kw: pytest.fail("parsed twice"))
    for name in ("甲", "乙"):
        prior = results.preview_result(query | {"worksheet": name, "rowOffset": 12}, cache=cache)
        assert prior["rows"] == [[name, str(i)] for i in (13, 14, 15)]
        assert prior["selectedWorksheet"] == name and prior["truncated"]


def test_snapshot_access_revision_and_root_are_rechecked(tmp_path, monkeypatch):
    path = data_csv(tmp_path / "data.csv")
    cache = TablePreviewCache()
    query = request(path)
    query.update(lastPage=True, fileRevision=results.preview_result(query)["fileRevision"])
    results.preview_result(query, cache=cache)
    other = tmp_path / "other"
    other.mkdir()
    with pytest.raises(results.ApiProblem):
        results.preview_result(query | {"root": str(other)}, cache=cache)
    original = Path.open
    with monkeypatch.context() as patch:
        def denied(item, *args, **kwargs):
            if item == path:
                raise PermissionError("locked")
            return original(item, *args, **kwargs)

        patch.setattr(Path, "open", denied)
        with pytest.raises(results.ApiProblem) as failed:
            results.preview_result(query, cache=cache)
        assert failed.value.code == "RESULT_PREVIEW_FAILED"

    replacement = data_csv(tmp_path / "other.csv", 28)
    original_get = cache.get

    def replace_during_hit(*args):
        item = original_get(*args)
        assert item is not None
        os.replace(replacement, path)
        return item

    monkeypatch.setattr(cache, "get", replace_during_hit)
    with pytest.raises(results.ApiProblem) as changed:
        results.preview_result(query, cache=cache)
    assert changed.value.code == "RESULT_PREVIEW_CHANGED"
    with pytest.raises(results.ApiProblem) as changed:
        results.preview_result(query, cache=cache)
    assert changed.value.code == "RESULT_PREVIEW_CHANGED"
    path.unlink()
    with pytest.raises(results.ApiProblem) as missing:
        results.preview_result(query, cache=cache)
    assert missing.value.code == "RESULT_FILE_NOT_FOUND"


def test_workbook_width_matches_direct_read_and_skipped_errors_stay_local(tmp_path):
    path = tmp_path / "sparse.xlsx"
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", """
        <worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
        <row r="1"><c r="A1"><v>1</v></c></row>
        <row r="3"><c r="A3" t="s"><v>-1</v></c></row>
        <row r="4"><c r="B4"><v>4</v></c></row>
        <row r="5"><c r="B5"><v>5</v></c></row>
        <row r="6"><c r="C6"><v>6</v></c></row>
        <row r="7"><c r="D7"><v>7</v></c></row>
        <row r="8"><c r="F8"><v>8</v></c></row>
        </sheetData></worksheet>""")
    query = request(path, 1)
    query.update(maxRows=2, fileRevision=results.preview_result(query)["fileRevision"])
    cache = TablePreviewCache()
    last = results.preview_result(query | {"lastPage": True}, cache=cache)
    assert len(last["headers"]) == 6
    prior = results.preview_result(query | {"rowOffset": 4}, cache=cache)
    assert prior == results.preview_result(query | {"rowOffset": 4}) and len(prior["headers"]) == 4
    with pytest.raises(results.ApiProblem) as failed:
        results.preview_result(query | {"rowOffset": 2}, cache=cache)
    assert failed.value.code == "RESULT_PREVIEW_FAILED"


def test_http_damaged_tail_never_returns_or_caches_a_partial_page(tmp_path):
    path = tmp_path / "写入中.xlsx"
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet = f'<worksheet xmlns="{namespace}"><sheetData>' + '<row><c><v>7</v></c></row>' * 2000

    def write_sheet(xml):
        with ZipFile(path, "w") as archive:
            archive.writestr("xl/worksheets/sheet1.xml", xml)

    with running_control_plane(tmp_path / "profile") as runtime:
        def read(status=200, **opts):
            response = _post(runtime, "/api/v1/result-previews", request(path) | opts)
            assert response[0] == status
            data = json_response(response)
            if status == 422:
                assert data["error"]["code"] == "RESULT_PREVIEW_FAILED"
                assert "重新选择文件" in data["error"]["message"] and "rows" not in data
            return data

        path.write_bytes(b"incomplete")
        read(422)
        write_sheet('<?xml version="1.0" encoding="unknown-xlsx-codec"?>' + sheet + '</sheetData></worksheet>')
        read(422)
        write_sheet(sheet + '<row><c><v>8')
        first = read()
        assert first["rows"] == [["7"]] * 3
        for _ in range(2):
            read(422, fileRevision=first["fileRevision"], lastPage=True)
        write_sheet(sheet + '<row><c><v>8</v></c></row></sheetData></worksheet>')
        assert read(409, fileRevision=first["fileRevision"], lastPage=True)["error"]["code"] == "RESULT_PREVIEW_CHANGED"
        assert read(fileRevision=read()["fileRevision"], lastPage=True)["rows"] == [["7"], ["7"], ["8"]]


def test_cache_bounds_eviction_and_parallel_readers():
    cache = TablePreviewCache(max_pages=2, max_bytes=512)

    def put(offset, length=3):
        cache.put(None, {"rowOffset": offset, "pageSize": 1, "rows": [["x" * length]],
                         "truncated": offset != 3, "fileRevision": "v"})

    put(1)
    put(2)
    assert cache.get("v", None, 1, 1)
    put(3)
    assert cache.get("v", None, 1, 2) is None
    assert cache.get("v", None, 1, None)["rowOffset"] == 3
    put(4, 1000)
    assert cache.get("v", None, 1, 4) is None
    put(4, 300)
    put(5, 300)
    assert cache.get("v", None, 1, 4) is None

    def use(i):
        offset = 1 + i % 5
        put(offset)
        page = cache.get("v", None, 1, offset)
        if page is not None:
            assert page["rowOffset"] == offset
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(use, range(500)))
