"""Engineering tables and bounded solver reports in the WinUI result browser."""

import codecs
from pathlib import Path

import pytest

from modules.control_plane import results
from modules.control_plane.contracts import ApiProblem
from modules.control_plane.result_preview_cache import TablePreviewCache
from modules.postprocessor.result_catalog import (
    REPORT_DESCRIPTIONS,
    classify_result,
    read_csv_preview,
    read_report_preview,
    result_section,
)
from modules.postprocessor.result_index import build_result_index
from tests.control_plane.test_api import api_request, json_response, running_control_plane


def request(path, **extra):
    return {"schemaVersion": 1, "root": str(path.parent), "path": str(path), **extra}


@pytest.mark.parametrize("codec", ["utf-8", "gb18030", "utf-16", "utf-32"])
def test_tsv_pages_keep_tabs_quoted_lines_and_data_row_numbers(tmp_path, codec):
    path = tmp_path / "对照.TSV"
    rows = ['0001\t-1.30E+02\t"引号""及\t制表符\r\n跨行"']
    rows += [f"{i:04}\t\t东,西" for i in range(2, 1556)]
    rows += ['1556\t0\t"末尾\t字段\r\n下一行"', "1557\t1\t"]
    path.write_bytes(("编号\t力\t说明\r\n" + "\r\n".join(rows)).encode(codec))
    payload = request(path, maxRows=10)
    cache = TablePreviewCache()
    head = results.preview_result(payload, cache=cache)
    assert head["kind"] == "table" and head["headers"] == ["编号", "力", "说明"]
    assert head["rows"][0] == ["0001", "-1.30E+02", '引号"及\t制表符\r\n跨行']
    assert head["rows"][1] == ["0002", "", "东,西"]
    assert read_csv_preview(path, 10) == (head["headers"], head["rows"])
    cont = payload | {"fileRevision": head["fileRevision"]}
    end = results.preview_result(cont | {"lastPage": True}, cache=cache)
    assert end["rowOffset"] == 1550 and not end["truncated"]
    assert end["rows"][-2:] == [["1556", "0", "末尾\t字段\r\n下一行"], ["1557", "1", ""]]
    for offset in [1540, 1020, 1530, 0, 1550]:
        page = results.preview_result(cont | {"rowOffset": offset}, cache=cache)
        assert page == results.preview_result(cont | {"rowOffset": offset})
        assert page["rows"][0][0] == f"{offset+1:04}"
    path.write_bytes(b"old\tnew\r\n1\t2")
    with pytest.raises(ApiProblem) as changed:
        results.preview_result(cont | {"lastPage": True}, cache=cache)
    assert changed.value.code == "RESULT_PREVIEW_CHANGED"


@pytest.mark.parametrize("bom, codec", [
    (b"", "utf-8"), (b"", "gb18030"), (codecs.BOM_UTF8, "utf-8"),
    (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be"),
    (codecs.BOM_UTF32_LE, "utf-32-le"), (codecs.BOM_UTF32_BE, "utf-32-be"),
])
@pytest.mark.parametrize("sep", ["\r\n", "\r", "\n"])
def test_report_tail_shows_complete_lines_in_the_head_encoding(tmp_path, bom, codec, sep):
    path = tmp_path / "试验.STA"
    line = "加载  0012   -3.5E+02" + sep
    last = "计算完成"
    body = "分析步" + sep + line * 300 + last
    path.write_bytes(bom + body.encode(codec))
    head, truncated, tail = read_report_preview(path, 515)
    assert truncated and body.startswith(head) and len(head) > 70
    assert body.endswith(tail) and tail.startswith(line) and tail.endswith(last)
    assert len(tail.encode(codec)) <= 515


def test_large_report_reads_only_edges_and_rejects_change(tmp_path, monkeypatch):
    path = tmp_path / "节点.rpt"
    path.write_bytes(b"HEADER\r\n" + b"  1     1E+03\r\n" * 100000 + b"END\r\n")
    reads = []
    original = Path.open

    class Probe:
        def __enter__(self):
            self.f = original(path, "rb")
            return self

        def __exit__(self, *_):
            self.f.close()

        def seek(self, *args):
            return self.f.seek(*args)

        def read(self, limit):
            reads.append((self.f.tell(), limit))
            return self.f.read(limit)

    with monkeypatch.context() as mp:
        mp.setattr(Path, "open", lambda self, mode: Probe())
        result = results.preview_result(request(path))
    assert reads == [(0, 256 * 1024 + 1), ((path.stat().st_size - 65536 + 3) // 4 * 4, 65536)]
    assert result["text"].startswith("HEADER\r\n") and result["textTail"].endswith("END\r\n")
    assert result["truncated"]
    old = results.read_report_preview

    def change(*args):
        value = old(*args)
        path.write_bytes(b"truncated")
        return value

    monkeypatch.setattr(results, "read_report_preview", change)
    with pytest.raises(ApiProblem) as error:
        results.preview_result(request(path))
    assert error.value.code == "RESULT_PREVIEW_CHANGED"


@pytest.mark.parametrize("extension", [".txt", ".json", ".ndjson", ".rpy", ".log", *REPORT_DESCRIPTIONS])
def test_replacement_during_text_read_rejects_old_contents(tmp_path, monkeypatch, extension):
    path = tmp_path / ("计算说明" + extension)
    path.write_bytes(b"old-value")
    replacement = tmp_path / "ready"
    replacement.write_bytes(b"new-value")
    reader = "read_report_preview" if extension in REPORT_DESCRIPTIONS or extension == ".log" else "read_text_preview"
    original = getattr(results, reader)

    def replace_after_read(*args):
        response = original(*args)
        replacement.replace(path)
        return response

    with monkeypatch.context() as patch:
        patch.setattr(results, reader, replace_after_read)
        with pytest.raises(ApiProblem) as changed:
            results.preview_result(request(path))
        assert changed.value.code == "RESULT_PREVIEW_CHANGED"
    assert results.preview_result(request(path))["text"] == "new-value"


@pytest.mark.parametrize("extension", [".msg", ".json"])
def test_change_time_is_sampled_before_and_after_text_read(tmp_path, monkeypatch, extension):
    path = tmp_path / ("试验" + extension)
    path.write_bytes(b"running")
    stamp = 1
    reader = "read_report_preview" if extension == ".msg" else "read_text_preview"
    original = getattr(results, reader)

    def read_and_advance(*args):
        nonlocal stamp
        response = original(*args)
        stamp += 1
        return response

    monkeypatch.setattr(results, "windows_change_time", lambda _: stamp)
    monkeypatch.setattr(results, reader, read_and_advance)
    with pytest.raises(ApiProblem) as changed:
        results.preview_result(request(path))
    assert changed.value.code == "RESULT_PREVIEW_CHANGED"


def test_binary_and_no_complete_tail_record(tmp_path):
    path = tmp_path / "未知.dat"
    path.write_bytes(b"ABC\x00def")
    with pytest.raises(ApiProblem) as error:
        results.preview_result(request(path))
    assert error.value.code == "RESULT_PREVIEW_FAILED"
    path.write_bytes(b"A" * (300 * 1024))
    preview = results.preview_result(request(path))
    assert preview["truncated"] and "textTail" not in preview


def test_new_formats_can_be_filtered_and_previewed_over_http(tmp_path):
    root = tmp_path / "结果"
    batch = root / "试验" / "20261231_092000"
    model = batch / "模型甲"
    model.mkdir(parents=True)
    for suffix in REPORT_DESCRIPTIONS:
        (model / ("试件" + suffix)).write_bytes("计算完成\r\n".encode("gb18030"))
    table = model / "读数.tsv"
    table.write_bytes("时间\t力\r\n0\t-3.25\r\n".encode())
    build_result_index(batch, classify_result, result_section)
    with running_control_plane(tmp_path / "profile") as runtime:
        def query(endpoint, payload, status=200):
            response = api_request(runtime, "/api/v1/" + endpoint, method="POST", payload=payload)
            assert response[0] == status, response
            return json_response(response)

        params = {"schemaVersion": 1, "root": str(root), "scope": str(model), "timeDirectory": str(batch)}
        reports = query("result-records", params | {"section": "info"})["records"]
        assert {r["suffix"] for r in reports} == set(REPORT_DESCRIPTIONS)
        for item in reports:
            preview = query("result-previews", request(Path(item["path"])))
            assert preview["kind"] == "text" and preview["text"] == "计算完成\r\n"
            assert "textTail" not in preview and not preview["truncated"]
        data, = query("result-records", params | {"section": "data"})["records"]
        assert data["name"] == table.name and data["section"] == "data"
        assert query("result-previews", request(table))["rows"] == [["0", "-3.25"]]
        assert query("result-previews", request(table, worksheet="表"), 400)["error"]["code"] == "INVALID_RESULT_WORKSHEET"
        report = model / "试件.sta"
        assert query("result-previews", request(report, lastPage=True), 400)["error"]["code"] == "INVALID_PREVIEW_PAGE"
        report.write_bytes(b"step\r\n" * 60000 + b"final")
        assert query("result-previews", request(report))["textTail"].endswith("final")
