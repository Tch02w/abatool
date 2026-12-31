"""Deep-page reuse must preserve full parsing, file checks and response isolation."""
from __future__ import annotations

import csv
import io
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipExtFile, ZipFile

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


@pytest.mark.parametrize("ext", [".csv", ".tsv"])
def test_cached_page_rejects_in_place_rewrite_with_restored_mtime(tmp_path, ext):
    path = tmp_path / ("加载点" + ext)
    path.write_bytes(b"force\n100\n200\n300\n555\n")
    query = request(path)
    cache = TablePreviewCache()
    first = results.preview_result(query, cache=cache)
    target = query | {"fileRevision": first["fileRevision"], "lastPage": True}
    assert results.preview_result(target, cache=cache)["rows"] == [["555"]]
    before = path.stat()
    time.sleep(0.04)  # Let the filesystem's change clock advance.
    with path.open("r+b") as stream:
        stream.seek(-4, 2)
        stream.write(b"999")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    after = path.stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (
        after.st_ino, after.st_size, after.st_mtime_ns,
    )
    for pages in (cache, None):
        with pytest.raises(results.ApiProblem) as changed:
            results.preview_result(target, cache=pages)
        assert changed.value.code == "RESULT_PREVIEW_CHANGED"
    fresh = results.preview_result(query, cache=cache)
    assert fresh["fileRevision"] != first["fileRevision"]
    target["fileRevision"] = fresh["fileRevision"]
    assert results.preview_result(target, cache=cache)["rows"] == [["999"]]


def test_volume_without_change_time_still_rechecks_file_size_and_selection(tmp_path, monkeypatch):
    path = data_csv(tmp_path / "force.csv")
    monkeypatch.setattr(results, "windows_change_time", lambda _: None)
    cache = TablePreviewCache()
    first = results.preview_result(request(path), cache=cache)
    query = request(path) | {"fileRevision": first["fileRevision"], "lastPage": True}
    assert results.preview_result(query, cache=cache)["rows"][-1][0] == "16"
    assert results.preview_result(query, cache=cache)["rows"][-1][0] == "16"
    data_csv(path, count=18)
    with pytest.raises(results.ApiProblem) as changed:
        results.preview_result(query, cache=cache)
    assert changed.value.code == "RESULT_PREVIEW_CHANGED"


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


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-32", "gb18030", "utf-16-be", "utf-32-be"])
def test_uncached_deep_page_seeks_to_a_logical_record(tmp_path, encoding, monkeypatch):
    path = data_csv(tmp_path / "长表.csv", 5017, encoding)
    if encoding.endswith("-be"):
        path.write_bytes("\ufeff".encode(encoding) + path.read_bytes())
    cache = TablePreviewCache()
    query = request(path, 12)
    query["fileRevision"] = results.preview_result(query, cache=cache)["fileRevision"]
    tail = results.preview_result(query | {"lastPage": True}, cache=cache)
    assert tail["rows"][-1][0] == "5016"
    # A different page size bypasses the page cache. Each data record spans
    # two physical lines. A byte count detects a silent full scan.
    target = query | {"maxRows": 17, "rowOffset": 17 * 281}
    reference = results.preview_result(target)
    original = Path.open
    reads = []

    class CountingReader(io.BufferedReader):
        def read1(self, *args):
            data = super().read1(*args)
            reads.append(len(data))
            return data

    def counted(item, *args, **kwargs):
        if item == path:
            return CountingReader(original(item, "rb", buffering=0))
        return original(item, *args, **kwargs)

    monkeypatch.setattr(Path, "open", counted)
    assert results.preview_result(target, cache=cache) == reference
    assert 0 < sum(reads) < path.stat().st_size // 3
    assert reference["rows"][0] == ["4777", '工况 "4777"\r\n力，4777']


def test_deep_csv_mixed_decoders_forward_seek_and_end_of_file(tmp_path):
    path = tmp_path / "无标记.csv"
    # Both decoders accept the prefix but produce different Chinese text.
    path.write_bytes(b"a\r\n" + "中文\r\n".encode() * 1600 + "中文\r\n".encode("gb18030") * 1600)
    cache = TablePreviewCache()
    query = request(path, 16)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    for opts in ({"rowOffset": 1088}, {"lastPage": True}, {"rowOffset": 1216},
                 {"rowOffset": 1584}, {"rowOffset": 1600}, {"rowOffset": 2272}, {"rowOffset": 3168}):
        assert results.preview_result(query | opts, cache=cache) == results.preview_result(query | opts)
    for start in (3200, 1 << 40):
        with pytest.raises(results.ApiProblem) as error:
            results.preview_result(query | {"rowOffset": start}, cache=cache)
        assert error.value.code == "RESULT_PAGE_UNAVAILABLE"


def test_csv_index_thins_and_deep_readers_share_only_complete_records(tmp_path):
    path = tmp_path / "long.csv"
    count = 1_100_032
    path.write_bytes(b"id\r" + b"\r" * count + b'"a\r\nb"\rfinal')
    cache = TablePreviewCache(max_pages=1)
    query = request(path, 64)
    revision = results.preview_result(query)["fileRevision"]
    query["fileRevision"] = revision
    tail = results.preview_result(query | {"lastPage": True}, cache=cache)
    assert tail["rows"][-2:] == [["a\r\nb"], ["final"]]
    index = cache.csv_indexes(revision)[1]["utf-8"]
    assert index.interval > 512 and 0 < len(index.marks) <= 1024
    index.marks.clear()
    assert cache.csv_indexes(revision)[1]["utf-8"].marks

    def check(start):
        result = results.preview_result(query | {"rowOffset": start}, cache=cache)
        assert result["rowOffset"] == start
        assert result["rows"] == ([[]] * 64 if start < count else tail["rows"])

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(check, range(count - 64 * 32, count + 1, 64)))


@pytest.mark.parametrize("count", [0, 1, 11, 12, 13, 35, 36, 37, 48, 49, 59, 60, 61, 2049])
def test_plain_csv_tail_and_preceding_pages_match_the_full_reader(tmp_path, count):
    path = tmp_path / "tail.csv"
    data = [f"{i},1.2e-9,,\r\n" for i in range(count)]
    if count > 60:
        data[-5:] = ['\r\n', '1,"A\rB\nC\r\nD"\n', '2,"a""b"\r\n', '3,Ｅ，Ｆ\n', '4,5,6']
    path.write_bytes(('i,value\r\n' + ''.join(data)).encode("utf-8-sig"))
    cache = TablePreviewCache()
    query = request(path, 12)
    revision = results.preview_result(query)["fileRevision"]
    query["fileRevision"] = revision
    end = results.preview_result(query | {"lastPage": True}, cache=cache)
    assert end == results.preview_result(query | {"lastPage": True})
    for n in range(1, 4):
        start = end["rowOffset"] - n * 12
        if start > 0:
            expected = results.preview_result(query | {"rowOffset": start})
            cached = cache.get(revision, None, 12, start)
            assert cached is not None and cached["truncated"] and cached["rows"] == expected["rows"]


@pytest.mark.parametrize("quoted", [True, False])
def test_plain_csv_tail_checks_field_limit_in_discarded_rows(tmp_path, quoted):
    path = tmp_path / "long.csv"
    field = "A" * (csv.field_size_limit() + 1)
    if quoted:
        field = '"' + field + '"'
    path.write_text("header\n" + "1\n" * 9000 + field + "\n" + "2\n" * 600, encoding="utf-8")
    cache = TablePreviewCache()
    query = request(path, 12)
    revision = results.preview_result(query, cache=cache)["fileRevision"]
    with pytest.raises(results.ApiProblem) as error:
        results.preview_result(query | {"lastPage": True, "fileRevision": revision}, cache=cache)
    assert error.value.code == "RESULT_PREVIEW_FAILED"
    assert cache.get(revision, None, 12, None) is None
    assert not cache.csv_indexes(revision)[1]


def test_csv_reselection_discards_inflight_offsets_and_pages(tmp_path, monkeypatch):
    path = data_csv(tmp_path / "曲线.csv", 3000)
    cache = TablePreviewCache()
    query = request(path, 12)
    monkeypatch.setattr(results, "_preview_revision", lambda *args: "same-revision")
    target = query | {"fileRevision": "same-revision", "lastPage": True}
    original = results.read_csv_page

    def reselect(*args, **kwargs):
        response = original(*args, **kwargs)
        path.write_text("编号\n" + "".join(f"{i}\n" for i in range(4000)), encoding="utf-8-sig")
        with monkeypatch.context() as current:
            current.setattr(results, "read_csv_page", original)
            results.preview_result(query, cache=cache)
        return response

    with monkeypatch.context() as patch:
        patch.setattr(results, "read_csv_page", reselect)
        results.preview_result(target, cache=cache)
    assert not cache.csv_indexes("same-revision")[1]
    assert results.preview_result(target, cache=cache)["rows"][-1] == ["3999"]


@pytest.mark.parametrize("nav", [{"lastPage": True}, {"rowOffset": 30}])
def test_xlsx_reselection_rejects_late_pages_even_with_preserved_metadata(tmp_path, monkeypatch, nav):
    path = tmp_path / "same.xlsx"

    def replace_sheet(prefix):
        book = Workbook()
        for i in range(80):
            book.active.append([prefix, i])
        book.save(path)

    replace_sheet("旧")
    cache = TablePreviewCache()
    query = request(path, 5)
    monkeypatch.setattr(results, "_preview_revision", lambda *args: "same-revision")
    args = query | {"fileRevision": "same-revision", **nav}
    original = results.read_workbook_preview

    def reselect(*a, **kw):
        reply = original(*a, **kw)
        replace_sheet("新")
        with monkeypatch.context() as current:
            current.setattr(results, "read_workbook_preview", original)
            assert results.preview_result(query, cache=cache)["rows"][0][0] == "新"
        return reply

    with monkeypatch.context() as patch:
        patch.setattr(results, "read_workbook_preview", reselect)
        results.preview_result(args, cache=cache)
    for offset in range(5, 80, 5):
        assert cache.get("same-revision", None, 5, offset) is None
    assert results.preview_result(args, cache=cache)["rows"][0][0] == "新"


def test_xlsx_deep_jump_reuses_neighbors_in_both_directions_without_extra_reads(tmp_path, monkeypatch):
    path = tmp_path / "中段.xlsx"
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    xml = f'<worksheet xmlns="{ns}"><sheetData>'
    xml += "".join(f'<row><c><v>{i}</v></c></row>' for i in range(1, 4001))
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", xml + "</sheetData></worksheet>")
    query = request(path, 5)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    offsets = range(1985, 2020, 5)
    references = {i: results.preview_result(query | {"rowOffset": i}) for i in offsets}
    cache = TablePreviewCache()
    actual_read = ZipExtFile.read
    reads = []

    def spy(stream, *args, **kwargs):
        block = actual_read(stream, *args, **kwargs)
        reads.append(len(block))
        return block

    monkeypatch.setattr(ZipExtFile, "read", spy)
    target = query | {"rowOffset": 2000}
    results.preview_result(target)
    direct = reads.copy()
    reads.clear()
    assert results.preview_result(target, cache=cache) == references[2000]
    assert reads == direct
    for start in offsets:
        assert results.preview_result(query | {"rowOffset": start}, cache=cache) == references[start]
    assert reads == direct


def _aligned_workbook(path, count, *, broken_at=None):
    # Each XML row starts at a known KiB boundary. Include Unicode and a line
    # break so a byte budget cannot be implemented by counting text lines.
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with ZipFile(path, "w", ZIP_DEFLATED) as archive, archive.open("xl/worksheets/sheet1.xml", "w") as sheet:
        sheet.write(f'<worksheet xmlns="{ns}"><sheetData>'.encode().ljust(1024))
        for number in range(1, count + 1):
            xml = f'<row r="{number}"><c t="inlineStr"><is><t>第{number}行\n力</t></is></c></row>'
            sheet.write((b"</wrong>" if number == broken_at else xml.encode()).ljust(1024))
        sheet.write(b"</sheetData></worksheet>")
    return path


@pytest.mark.parametrize(("offset", "extra_blocks"), [(128, 0), (1024, 1), (6144, 4)])
def test_xlsx_deep_read_budget_and_full_neighbor_values(tmp_path, monkeypatch, offset, extra_blocks):
    path = _aligned_workbook(tmp_path / "长表.xlsx", offset + 120)
    query = request(path, 8)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    target = query | {"rowOffset": offset}
    original = ZipExtFile.read
    reads = []

    def measure(stream, *args, **kwargs):
        block = original(stream, *args, **kwargs)
        reads.append(len(block))
        return block

    monkeypatch.setattr(ZipExtFile, "read", measure)
    expected = results.preview_result(target)
    direct = sum(reads)
    reads.clear()
    assert results.preview_result(target, cache=cache) == expected
    assert sum(reads) - direct == extra_blocks * 16384
    reads.clear()
    for page in range(-12, 2 * extra_blocks + 1):
        start = offset + page * 8
        response = results.preview_result(query | {"rowOffset": start}, cache=cache)
        assert response["rowOffset"] == start and response["truncated"]
        assert response["rows"] == [[f"第{i}行\n力"] for i in range(start + 1, start + 9)]
    assert not reads
    assert cache.get(query["fileRevision"], None, 8, offset + (2 * extra_blocks + 1) * 8) is None
    assert cache.get(query["fileRevision"], None, 8, offset - 13 * 8) is None


@pytest.mark.parametrize(("step", "reads"), [(8, 3), (-8, 2)])
def test_xlsx_round_trip_retains_viewed_pages_without_counting_prefetch(tmp_path, monkeypatch, step, reads):
    path = _aligned_workbook(tmp_path / "往返.xlsx", 4700)
    query = request(path, 8)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    original = results.read_workbook_preview
    parsed = []

    def observe(*args, **kwargs):
        parsed.append(kwargs["row_offset"])
        return original(*args, **kwargs)

    monkeypatch.setattr(results, "read_workbook_preview", observe)
    pages = []
    for i in range(21):
        offset = 4400 + step * i
        response = results.preview_result(query | {"rowOffset": offset}, cache=cache)
        assert response["rows"][0] == [f"第{offset + 1}行\n力"]
        pages.append(response)
    assert len(parsed) == reads
    for page in reversed(pages[:-1]):
        assert results.preview_result(query | {"rowOffset": page["rowOffset"]}, cache=cache) == page
    assert len(parsed) == reads


def test_optional_xlsx_read_does_not_hide_or_propagate_later_corruption(tmp_path):
    # Offset 1024 needs rows 1025..1033 in block 65. The next block is broken.
    path = _aligned_workbook(tmp_path / "中断.xlsx", 1100, broken_at=1040)
    query = request(path, 8)
    revision = results.preview_result(query)["fileRevision"]
    query["fileRevision"] = revision
    cache = TablePreviewCache()
    target = query | {"rowOffset": 1024}
    assert results.preview_result(target, cache=cache) == results.preview_result(target)
    assert cache.get(revision, None, 8, 1032) is None
    with pytest.raises(results.ApiProblem) as problem:
        results.preview_result(query | {"rowOffset": 1032}, cache=cache)
    assert problem.value.code == "RESULT_PREVIEW_FAILED"
    assert cache.get(revision, None, 8, 1032) is None
    assert results.preview_result(target, cache=cache) == results.preview_result(target)


def test_xlsx_mid_sheet_neighbor_width_and_invalid_cells_are_local(tmp_path):
    path = tmp_path / "width.xlsx"
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", f"""<worksheet xmlns="{ns}"><sheetData>
        <row r="1"><c><v>1</v></c></row><row r="4"><c r="B4"><v>4</v></c></row>
        <row r="5"><c r="C5"><v>5</v></c></row><row r="6"/><row r="7"><c r="D7"><v>7</v></c></row>
        <row r="8"><c r="D8"><v>8</v></c></row><row r="9"><c r="E9"><v>9</v></c></row>
        <row r="10"><c r="F10"><v>10</v></c></row><row r="11"><c><v>11</v></c></row>
        <row r="12"><c t="s"><v>-1</v></c></row><row r="13"/><row r="14"/>
        </sheetData></worksheet>""")
    query = request(path, 2)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    results.preview_result(query | {"rowOffset": 6}, cache=cache)
    for start in (2, 4, 6, 8):
        expected = results.preview_result(query | {"rowOffset": start})
        assert cache.get(query["fileRevision"], None, 2, start) is not None
        assert results.preview_result(query | {"rowOffset": start}, cache=cache) == expected
    assert cache.get(query["fileRevision"], None, 2, 10) is None
    with pytest.raises(results.ApiProblem) as invalid:
        results.preview_result(query | {"rowOffset": 10}, cache=cache)
    assert invalid.value.code == "RESULT_PREVIEW_FAILED"
    assert "负数" in invalid.value.details["reason"]
    with pytest.raises(results.ApiProblem) as error:
        results.preview_result(query | {"rowOffset": 16}, cache=cache)
    assert error.value.code == "RESULT_PAGE_UNAVAILABLE"


@pytest.mark.parametrize("size", [1, 2, 4, 7, 25, 100])
def test_xlsx_explicit_page_reuse_matches_sparse_direct_reads(tmp_path, size):
    path = tmp_path / "稀疏.xlsx"
    book = Workbook()
    sheet = book.active
    for i in range(1, 622):
        if i % 9 and not 190 <= i < 305:
            sheet.cell(i, min(35, i // 30 + 1), f"行{i}")
    last = sheet.max_row
    assert last == 620
    book.save(path)
    query = request(path, size)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    for target in (1, 310, 180, 303, last, 422, 60):
        start = ((target - 1) // size) * size
        for delta in (0, -1, -2, -3, 1, 2, 3):
            pos = start + delta * size
            if 0 <= pos < last:
                args = query | {"rowOffset": pos}
                assert results.preview_result(args, cache=cache) == results.preview_result(args)


def test_xlsx_later_invalid_row_does_not_invalidate_requested_page(tmp_path):
    path = tmp_path / "顺序.xlsx"
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}"><sheetData>'
                         + "<row><c><v>1</v></c></row>" * 21
                         + '<row r="21"/></sheetData></worksheet>')
    query = request(path, 4)
    query["fileRevision"] = results.preview_result(query)["fileRevision"]
    cache = TablePreviewCache()
    target = query | {"rowOffset": 16}
    assert results.preview_result(target, cache=cache) == results.preview_result(target)
    with pytest.raises(results.ApiProblem) as error:
        results.preview_result(query | {"rowOffset": 20}, cache=cache)
    assert "顺序" in error.value.details["reason"]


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
