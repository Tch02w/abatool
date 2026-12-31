"""Compile the checked-in manuals into a relocatable file:// help site."""

from __future__ import annotations

import argparse
import html
import json
import posixpath
import re
import shutil
import unicodedata
from pathlib import Path
from string import Template
from urllib.parse import unquote, urlsplit

import mistune

GUIDE = "docs/repowiki/user-guide.md"
POST = "docs/repowiki/postprocessor.md"
PAGES = {
    "新建作业": "new-job",
    "作业队列": "job-queue",
    "作业概览和日志": "job-overview",
    "计算资源和服务器": "compute-resources",
    "重启动链": "restart-chain",
    "ODB 合并": "odb-merge",
    "ODB 后处理": "odb-postprocessing",
    "结果浏览": "result-browser",
}
HEADING = re.compile(r'<h([1-6]) id="([^"]*)">(.*?)</h\1>', re.DOTALL)


def plain(rendered: str) -> str:
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", rendered)).split())


def slug(text: str) -> str:
    return "".join(
        char for char in text.strip().lower()
        if char in " -_" or unicodedata.category(char)[0] in "LMN"
    ).replace(" ", "-")


def split_guide(text: str) -> tuple[dict[str, str], dict[str, str]]:
    pages = {"index.html": ""}
    anchors = {}
    for part in re.split(r"(?m)(?=^## )", text):
        heading = part.split("\n", 1)[0].removeprefix("## ").strip()
        route = PAGES.get(heading)
        target = route + ".html" if route else "index.html"
        if route:
            if target in pages:
                raise ValueError(f"重复的页面标题 {heading}")
            pages[target] = part[1:]  # Promote this page title to H1.
        else:
            pages[target] += part
        for title in re.findall(r"(?m)^#{1,6} (.+)$", part):
            anchors[slug(title)] = target
    for title, route in PAGES.items():
        if route + ".html" not in pages:
            raise ValueError(f"手册缺少页面 {title}")
    return pages, anchors


class Renderer(mistune.HTMLRenderer):
    def __init__(self, source: str, page: str, guide_anchors: dict[str, str]):
        super().__init__(escape=True)
        self.source = source
        self.page = page
        self.guide_anchors = guide_anchors
        self.anchors = set()

    def heading(self, text, level, **attrs):
        title = html.unescape(re.sub("<[^>]*>", "", text))
        anchor = base = slug(title)
        n = 0
        while anchor in self.anchors:
            n += 1
            anchor = f"{base}-{n}"
        self.anchors.add(anchor)
        return f'<h{level} id="{anchor}">{text}</h{level}>\n'

    def relative(self, path: str) -> str:
        return posixpath.relpath(path, posixpath.dirname(self.page) or ".")

    def destination(self, url: str, image=False) -> str | None:
        parts = urlsplit(url)
        if parts.scheme or parts.netloc:
            return url if not image and parts.scheme in {"http", "https"} and parts.netloc else None
        path = unquote(parts.path)
        if "\\" in path or ":" in path or path.startswith("/"):
            return None
        path = posixpath.normpath(posixpath.join(posixpath.dirname(self.source), path)) if path else self.source
        if path.startswith("../"):
            return None
        if image:
            return self.relative(path) if path.endswith(".png") else None
        if not path.endswith(".md"):
            return None
        anchor = unquote(parts.fragment)
        page = self.guide_anchors.get(anchor, "index.html") if path == GUIDE else path[:-3] + ".html"
        return self.relative(page) + ("#" + anchor if anchor else "")

    def link(self, text, url, title=None):
        target = self.destination(url)
        if not target:
            return text
        if target.startswith(("https:", "http:")):
            return f'<a class="external" href="{html.escape(target, quote=True)}" rel="noreferrer">{text} ↗</a>'
        return super().link(text, target, title)

    def image(self, text, url, title=None):
        target = self.destination(url, image=True)
        return super().image(text, target, title) if target else text

    def table_cell(self, text, align=None, head=False):
        # The default renderer emits inline styles, blocked by the offline CSP.
        tag = "th" if head else "td"
        attr = f' class="align-{align}"' if align in {"center", "right"} else ""
        return f"<{tag}{attr}>{text}</{tag}>\n"


def search_entries(source, page, content):
    if source not in {GUIDE, POST}:
        return
    matches = list(HEADING.finditer(content))
    history = False
    for i, match in enumerate(matches):
        title = plain(match[3])
        if match[1] == "2":
            history = title.startswith(("2026-", "当前可用性验收边界", "旧版一致性基准"))
        if history or not title:
            continue
        end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        yield [page + "#" + match[2], title, plain(content[match.end():end])]


def build_help(root: Path, output: Path) -> None:
    source_dir = root / "packaging/help"
    template = Template((source_dir / "page.html").read_text("utf-8"))
    output.mkdir(parents=True, exist_ok=True)
    for asset in ("manual.css", "manual.js"):
        shutil.copy2(source_dir / asset, output / asset)
    for asset in (root / "docs").rglob("*.png"):
        dest = output / asset.relative_to(root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(asset, dest)
    guide, anchors = split_guide((root / GUIDE).read_text("utf-8"))
    sources = {page: (GUIDE, text) for page, text in guide.items()}
    for path in [*sorted((root / "docs").rglob("*.md")), root / "AGENTS.md", root / "tests/winui_explorer/README.md"]:
        source = path.relative_to(root).as_posix()
        if source != GUIDE:
            sources[source[:-3] + ".html"] = source, path.read_text("utf-8")
    sources["README.html"] = "README.md", (root / "README.md").read_text("utf-8")
    entries = []
    for page, (source, text) in sources.items():
        renderer = Renderer(source, page, anchors)
        render = mistune.create_markdown(renderer=renderer, plugins=["table", "strikethrough"])
        content = render(text)
        first = HEADING.search(content)
        title = plain(first[3]) if first else Path(source).stem
        entries.extend(search_entries(source, page, content))
        nav = []
        for label, route in [("手册首页", "index"), *PAGES.items(), ("后处理详解", POST[:-3]),
                             ("项目交接", "docs/INDEX")]:
            href = route + ".html"
            active = ' aria-current="page"' if href == page else ""
            nav.append(f'<a href="{renderer.relative(href)}"{active}>{html.escape(label)}</a>')
        links = [
            f'<a href="#{match[2]}">{html.escape(plain(match[3]))}</a>'
            for match in HEADING.finditer(content) if match[1] in {"2", "3"}
        ]
        toc = '<div class="label">本页目录</div>' + "".join(links) if links else ""
        dest = output / page
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(template.substitute(
            prefix=renderer.relative("index.html").removesuffix("index.html"),
            title=html.escape(title), nav="\n".join(nav), toc=toc, article=content,
        ), encoding="utf-8", newline="\n")
    payload = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    (output / "search.js").write_text("const manualSections = " + payload + ";\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    build_help(Path(__file__).resolve().parents[1], parser.parse_args().output)
