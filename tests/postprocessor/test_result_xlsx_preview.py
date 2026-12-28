"""Real ZIP/XML previews must not materialize unused workbook strings."""
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

from modules.postprocessor.result_catalog import (
    WorksheetUnavailable,
    read_workbook_preview,
    read_xlsx_preview,
)

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def workbook(path: Path, rows: str, *, string_count: int = 20000) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        with archive.open("xl/sharedStrings.xml", "w") as stream:
            stream.write(f'<sst xmlns="{NS}">'.encode())
            stream.write('<si><r><t>载荷</t></r><r><t> N</t></r></si>'.encode())
            for index in range(1, string_count):
                stream.write(f'<si><t>value-{index}-{"x" * 128}</t></si>'.encode())
            stream.write(b"</sst>")
        archive.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{NS}"><sheetData>{rows}</sheetData></worksheet>')
    return path


def track_shared_reads(monkeypatch):
    counts = []
    original = zipfile.ZipExtFile.read

    def read(stream, size=-1):
        data = original(stream, size)
        if stream.name == "xl/sharedStrings.xml":
            counts.append(len(data))
        return data

    monkeypatch.setattr(zipfile.ZipExtFile, "read", read)
    return counts


def test_early_preview_stops_before_unused_shared_string_tail(tmp_path, monkeypatch):
    path = workbook(tmp_path / "large.xlsx", '<row r="1"><c r="A1" t="s"><v>0</v></c>'
                    '<c r="B1" t="s"><v>5</v></c><c r="C1" t="s"><v>0</v></c></row>')
    reads = track_shared_reads(monkeypatch)
    headers, rows = read_xlsx_preview(path, 1)
    assert headers == ["A", "B", "C"]
    assert rows == [["载荷 N", "value-5-" + "x" * 128, "载荷 N"]]
    with zipfile.ZipFile(path) as archive:
        string_bytes = archive.getinfo("xl/sharedStrings.xml").file_size
    assert sum(reads) < string_bytes // 10, "Preview read the unused shared-string tail"


def test_numeric_and_inline_preview_never_reads_shared_strings(tmp_path, monkeypatch):
    path = workbook(tmp_path / "numeric.xlsx", '<row r="1"><c r="A1"><v>12.5</v></c>'
                    '<c r="B1" t="inlineStr"><is><t>说明</t></is></c></row>')
    reads = track_shared_reads(monkeypatch)
    assert read_xlsx_preview(path, 1) == (["A", "B"], [["12.5", "说明"]])
    assert sum(reads) == 0


def test_late_shared_reference_is_resolved_without_losing_order(tmp_path):
    path = workbook(tmp_path / "late.xlsx", '<row r="1"><c r="A1" t="s"><v>19999</v></c>'
                    '<c r="B1" t="s"><v>0</v></c></row>')
    assert read_xlsx_preview(path, 1) == (["A", "B"], [["value-19999-" + "x" * 128, "载荷 N"]])


@pytest.mark.parametrize("reference", ["-1", "99", "not-an-index"])
def test_invalid_shared_reference_is_an_error_not_a_blank_or_other_cell(tmp_path, reference):
    path = workbook(tmp_path / "invalid.xlsx", f'<row r="1"><c r="A1" t="s"><v>{reference}</v></c></row>', string_count=2)
    with pytest.raises((ValueError, IndexError)):
        read_xlsx_preview(path, 1)


def test_first_sheet_relationship_sparse_rows_and_cached_formula(tmp_path):
    path = tmp_path / "first-sheet.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/workbook.xml", f'<workbook xmlns="{NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="首表" r:id="rId2"/></sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId2" Target="/xl/worksheets/sheet2.xml"/></Relationships>')
        archive.writestr("xl/worksheets/sheet2.xml", f'<worksheet xmlns="{NS}"><dimension ref="A1:D100"/><sheetData><row r="2"><c r="C2"><f>1+2</f><v>3</v></c><c r="D2" t="inlineStr"><is><t>首表</t></is></c></row></sheetData></worksheet>')
    assert read_xlsx_preview(path, 2) == (["A", "B", "C", "D"], [["", "", "", ""], ["", "", "3", "首表"]])


def test_tail_retains_columns_and_reads_only_strings_used_by_last_page(tmp_path, monkeypatch):
    path = workbook(tmp_path / "sparse.xlsx",
        '<row r="1"><c r="J1" t="s"><v>19999</v></c></row>'
        '<row r="1048576"><c r="B1048576" t="s"><v>2</v></c></row>')
    reads = track_shared_reads(monkeypatch)
    with zipfile.ZipFile(path) as archive:
        size = archive.getinfo("xl/sharedStrings.xml").file_size
    end = read_workbook_preview(path, 50, row_offset=None)
    assert end.row_offset == 1048550 and len(end.rows) == 26
    assert end.headers == list("ABCDEFGHIJ") and end.rows[:-1] == [[""] * 10] * 25
    assert end.rows[-1][1].startswith("value-2-") and 0 < sum(reads) < size // 10
    assert end == read_workbook_preview(path, 50, row_offset=1048550)


def test_workbook_picker_reads_only_the_selected_visible_data_sheet(tmp_path, monkeypatch):
    path = workbook(tmp_path / "sheets.xlsx", '<row r="1"><c t="s"><v>5</v></c></row>')
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("xl/workbook.xml", f'<workbook xmlns="{NS}" xmlns:r="{rel}"><sheets>'
                         '<sheet name="旧表" state="hidden" r:id="hidden"/>'
                         '<sheet name="内部" state="veryHidden" r:id="internal"/>'
                         '<sheet name="图形" r:id="chart"/><sheet name="摘要" r:id="front"/>'
                         '<sheet name="稀疏数据" r:id="data"/><sheet name="空表" r:id="blank"/>'
                         '</sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{ns}">'
                         f'<Relationship Id="chart" Type="{rel}/chartsheet" Target="chartsheets/chart.xml"/>'
                         f'<Relationship Id="front" Type="{rel}/worksheet" Target="worksheets/sheet5.xml"/>'
                         f'<Relationship Id="data" Type="{rel}/worksheet" Target="/xl/worksheets/sheet1.xml"/>'
                         f'<Relationship Id="blank" Type="{rel}/worksheet" Target="worksheets/sheet2.xml"/>'
                         '</Relationships>')
        archive.writestr("xl/worksheets/sheet5.xml", f'<worksheet xmlns="{NS}"><sheetData><row r="1">'
                         '<c t="inlineStr"><is><t>完成</t></is></c></row></sheetData></worksheet>')
        archive.writestr("xl/worksheets/sheet2.xml", f'<worksheet xmlns="{NS}"><sheetData/></worksheet>')
    reads = track_shared_reads(monkeypatch)
    front = read_workbook_preview(path, 1)
    assert front.worksheets == ["摘要", "稀疏数据", "空表"] and front.selected == "摘要"
    assert front.rows == [["完成"]] and sum(reads) == 0
    empty = read_workbook_preview(path, 1, "空表")
    assert empty.selected == "空表" and not empty.headers and not empty.rows
    with zipfile.ZipFile(path) as archive:
        size = archive.getinfo("xl/sharedStrings.xml").file_size
    data = read_workbook_preview(path, 1, "稀疏数据")
    assert data.rows == [["value-5-" + "x" * 128]] and 0 < sum(reads) < size // 10
    for name in ("旧表", "内部", "图形", "../worksheets/sheet1.xml", "已改名"):
        with pytest.raises(WorksheetUnavailable):
            read_workbook_preview(path, 1, name)


@pytest.mark.parametrize(("state", "target", "mode", "message"), [
    ("hidden", "worksheets/sheet1.xml", "Internal", "没有可预览"),
    ("visible", "../../outside.xml", "Internal", "超出工作簿范围"),
    ("visible", "reference.xml", "External", "工作簿内"),
])
def test_unavailable_or_invalid_worksheet_relationship(tmp_path, state, target, mode, message):
    path = tmp_path / "invalid-catalog.xlsx"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/workbook.xml", f'<workbook xmlns="{NS}" xmlns:r="{rel}"><sheets>'
                         f'<sheet name="唯一" state="{state}" r:id="r1"/></sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         f'<Relationship Id="r1" Type="{rel}/worksheet" Target="{target}" TargetMode="{mode}"/></Relationships>')
    with pytest.raises(ValueError, match=message):
        read_workbook_preview(path)


def test_early_preview_closes_sheet_and_shared_string_parsers(tmp_path, monkeypatch):
    from modules.postprocessor import result_catalog

    path = workbook(tmp_path / "early.xlsx", '<row><c t="s"><v>0</v></c></row>' * 500, string_count=500)
    readers = []
    original = result_catalog._xml_items

    def observe(*args):
        items = original(*args)
        readers.append(items)
        return items

    monkeypatch.setattr(result_catalog, "_xml_items", observe)
    assert read_workbook_preview(path, 1).rows == [["载荷 N"]]
    assert len(readers) == 2
    for items in readers:
        assert next(items, None) is None


@pytest.mark.parametrize("chunk_size", [1, 19, 16384])
def test_block_boundaries_keep_complete_rows_and_shared_text(tmp_path, monkeypatch, chunk_size):
    path = tmp_path / "分块.xlsx"
    text = "受力图" * 2600
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/sharedStrings.xml", f'<sst xmlns="{NS}"><si><r><t>{text}</t></r>'
                         '<r><t>&amp;末尾</t></r></si><si><t>不使用</t></si></sst>')
        xml = (f'<?xml version="1.0" encoding="UTF-16"?><s:worksheet xmlns:s="{NS}">'
               '<s:dimension ref="A1:AB7777"/><s:sheetData>'
               '<s:row><s:c r="Z1"><s:v>7</s:v></s:c></s:row><s:row/>'
               '<s:row r="5"><s:c r="AA5" t="s"><s:v>0</s:v></s:c>'
               f'<s:c t="inlineStr"><s:is><s:t>{text}尾</s:t></s:is></s:c></s:row>'
               '<s:row><s:c><s:f>1+2</s:f><s:v>3</s:v></s:c></s:row>'
               '</s:sheetData><s:extLst><s:row r="99"/></s:extLst></s:worksheet>')
        archive.writestr("xl/worksheets/sheet1.xml", xml.encode("utf-16"))
    read = zipfile.ZipExtFile.read
    monkeypatch.setattr(zipfile.ZipExtFile, "read", lambda f, n=-1: read(f, min(chunk_size, n)))
    last = read_workbook_preview(path, 3, row_offset=None)
    assert last == read_workbook_preview(path, 3, row_offset=3)
    assert last.row_offset == 3 and last.headers[-2:] == ["AA", "AB"]
    assert last.rows == [[""] * 28, [""] * 26 + [text + "&末尾", text + "尾"], ["3"] + [""] * 27]


@pytest.mark.parametrize("xml", [
    "", "<worksheet", f'<worksheet xmlns="{NS}"><sheetData><row><c><v>1',
    f'<worksheet xmlns="{NS}"><sheetData><row/></sheetData>',
    f'<worksheet xmlns="{NS}"><sheetData/></worksheet><other/>',
])
def test_unfinished_xml_never_delivers_a_partial_tail(tmp_path, xml):
    path = tmp_path / "damaged.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", xml)
    with pytest.raises(ElementTree.ParseError):
        read_workbook_preview(path, 1, row_offset=None)


def test_first_page_does_not_consume_the_sheet_or_its_metadata_tail(tmp_path, monkeypatch):
    path = tmp_path / "long.xlsx"
    xml = (f'<worksheet xmlns="{NS}"><sheetData>' + '<row><c><v>1</v></c></row>' * 5000 +
           '</sheetData><extLst>' + 'x' * 500000 + '</extLst></worksheet>')
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", xml)
    read = zipfile.ZipExtFile.read
    sizes = []

    def count(stream, n=-1):
        block = read(stream, n)
        sizes.append(len(block))
        return block

    monkeypatch.setattr(zipfile.ZipExtFile, "read", count)
    assert read_workbook_preview(path, 2).rows == [["1"], ["1"]]
    assert 0 < sum(sizes) <= 16384
    sizes.clear()
    assert read_workbook_preview(path, 2, row_offset=None).row_offset == 4998
    assert sum(sizes) < len(xml) // 3


def test_tail_skips_unused_shared_references_in_previous_page(tmp_path, monkeypatch):
    rows = ('<row r="1"><c><v>1</v></c></row>'
            '<row r="2"><c t="s"><v>19999</v></c></row>'
            '<row r="3"><c><v>3</v></c></row>')
    path = workbook(tmp_path / "tail.xlsx", rows)
    reads = track_shared_reads(monkeypatch)
    previous = []
    assert read_workbook_preview(path, 1, row_offset=None, preceding=previous).rows == [["3"]]
    assert not reads and not previous
    assert read_workbook_preview(path, 1, row_offset=1).rows[0][0].startswith("value-19999-")
