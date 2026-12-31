"""A relocated release must identify itself and have usable offline documentation."""

import hashlib
import html
import importlib
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def release_tools(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "packaging"))
    return importlib.import_module("build_release"), importlib.import_module("release_inventory")


def test_release_readme_and_manifest_use_the_same_source(release_tools, tmp_path, monkeypatch):
    _, inventory = release_tools
    previous = "a" * 40
    current = "b" * 40
    replies = iter((previous, "", current, " M README.md"))
    monkeypatch.setattr(inventory.subprocess, "check_output", lambda *args, **kwargs: next(replies))

    for revision, dirty in ((previous, False), (current, True)):
        assert inventory.write_release_manifest(ROOT, tmp_path) == 1
        manifest = json.loads((tmp_path / "release-manifest.json").read_bytes())
        raw = (tmp_path / "README.md").read_bytes()
        readme = raw.decode("utf-8")
        assert manifest["sourceCommit"] == revision and revision in readme
        assert manifest["sourceDirty"] is dirty
        assert ("含未提交的改动" if dirty else "与提交一致") in readme
        assert manifest["files"]["README.md"] == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    assert previous not in readme


def _heading_anchors(content):
    """Match the ATX headings and duplicate suffixes used in the bundled Markdown."""
    anchors = set()
    for heading in re.findall(r"^#{1,6}[ \t]+(.+)$", content, re.MULTILINE):
        title = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", heading.strip()).lower()
        slug = "".join(
            char for char in title if char in " -_" or unicodedata.category(char)[0] in "LMN"
        ).replace(" ", "-")
        anchor = slug
        index = 0
        while anchor in anchors:
            index += 1
            anchor = f"{slug}-{index}"
        anchors.add(anchor)
    return anchors


def test_shipped_documentation_links_resolve_inside_relocated_package(release_tools, tmp_path):
    build, inventory = release_tools
    bundle = tmp_path / "任意位置 工作台"
    bundle.mkdir()
    (bundle / "AbaqusTools.WinUI.exe").touch()
    build.copy_release_docs(ROOT, bundle)
    inventory.write_release_manifest(ROOT, bundle)
    _check_offline_site(bundle)

    entry = (bundle / "README.md").read_text(encoding="utf-8")
    for target in ("AbaqusTools.WinUI.exe", "release-manifest.json", "Check-Workbench.ps1", "docs/repowiki/user-guide.md",
                   "docs/repowiki/postprocessor.md"):
        assert f"]({target})" in entry
    assert "GPTWork" not in entry
    # The bundle substitutes its own README. Source-tree links can resolve to the
    # file while still targeting a section missing from the portable version.
    documents = {
        path.resolve(): re.sub(r"^```.*?^```[ \t]*$", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE | re.DOTALL)
        for path in bundle.rglob("*.md")
    }
    headings = {path: _heading_anchors(content) for path, content in documents.items()}
    for document, content in documents.items():
        for target in re.findall(r"\]\(([^\s)]+)\)", content):
            url = urlsplit(target.strip("<>"))
            if url.scheme or url.netloc:
                continue
            resolved = (document.parent / unquote(url.path)).resolve() if url.path else document
            assert resolved.is_relative_to(bundle) and resolved.exists(), f"{document}: {target}"
            if url.fragment and resolved.suffix.lower() == ".md":
                assert unquote(url.fragment) in headings[resolved], f"{document}: {target}"


def _check_offline_site(bundle: Path) -> None:
    site = bundle / "Help"
    inventory = json.loads((bundle / "release-manifest.json").read_bytes())["files"]
    pages = {page: page.read_text("utf-8") for page in site.rglob("*.html")}
    anchors = {}
    for page, document in pages.items():
        identifiers = re.findall(r' id="([^"]*)"', document)
        assert len(identifiers) == len(set(identifiers)), page
        anchors[page] = set(identifiers)
        assert page.relative_to(bundle).as_posix() in inventory
        assert 'http-equiv="Content-Security-Policy"' in document
        assert ' style="' not in document
    for page, document in pages.items():
        for kind, raw in re.findall(r' (href|src)="([^"]*)"', document):
            url = urlsplit(html.unescape(raw))
            if url.scheme:
                assert kind == "href" and url.scheme in {"http", "https"}
                continue
            asset = (page.parent / unquote(url.path)).resolve() if url.path else page
            assert asset.is_relative_to(site) and asset.is_file(), (page, raw)
            assert asset.relative_to(bundle).as_posix() in inventory
            if url.fragment:
                assert unquote(url.fragment) in anchors[asset], (page, raw)
    shell = ET.parse(ROOT / "winui/AbaqusTools.WinUI/MainWindow.xaml")
    tags = [item.attrib["Tag"] for item in shell.findall(".//{*}NavigationViewItem")]
    assert len(tags) == 8
    for route in [*tags, "index", "docs/INDEX"]:
        page = site / (route + ".html")
        assert 'aria-current="page"' in pages[page]
        assert "<h1 " in pages[page]
    search = (site / "search.js").read_text("utf-8")
    entries = json.loads(search.removeprefix("const manualSections = ").removesuffix(";\n"))
    assert all(any(path.startswith(tag + ".html#") for path, _, _ in entries) for tag in tags)
    assert any(title == "按变量选择数据、静图和动画" for _, title, _ in entries)
    # Index the choices and expected result together, so a search opens the
    # relevant example rather than a general chapter about other exports.
    for term, route, details in (
        ("资源刷新", "compute-resources.html", ("列标题", "CPU 占用", "内存占用", "运行 / 等待", "计算目录")),
        ("键盘连续翻页", "result-browser.html", ("文件列表", "预览", "空格", "Shift+Tab")),
        ("混合输出", "docs/repowiki/postprocessor.html", ("U3", "RF3", "CAREA", "PNG", "GIF", "仅 U3 + RF3")),
    ):
        matches = [(path, title, body) for path, title, body in entries if term in title]
        assert matches, term
        path, title, body = matches[0]
        assert path.startswith(route + "#")
        assert all(detail in title + body for detail in details), title
    assert any("荷载分担" in body for _, _, body in entries)
    assert not any("旧版一致性基准" == title for _, title, _ in entries)
    for path, _, _ in entries:
        page, heading = path.split("#")
        assert heading in anchors[site / page]


def test_manual_does_not_embed_untrusted_markup_or_fetch_images(release_tools):
    help_module = importlib.import_module("build_help")
    renderer = help_module.Renderer(help_module.GUIDE, "index.html", {})
    render = help_module.mistune.create_markdown(renderer=renderer)
    result = render('<script>alert(1)</script>\n\n![图](https://example.org/x.png) [文档](file:///D:/x.md)')
    assert "<script>" not in result and "<img" not in result and "file:" not in result
    assert renderer.destination("../../../outside.md") is None
    assert renderer.destination("javascript:alert") is None
    assert renderer.destination("https://example.org/doc") == "https://example.org/doc"
