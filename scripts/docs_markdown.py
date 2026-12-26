"""Publish agent-readable pages alongside a strict Zensical build (Python 3.11+)."""
from html import escape
from pathlib import Path
import json
import os
import re
import textwrap
import tomllib
from urllib.parse import urljoin, unquote

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SITE = ROOT / "site"


def pages(nav, group="Start here"):
    for entry in nav:
        for label, value in entry.items():
            if isinstance(value, list):
                yield from pages(value, label)
            else:
                yield group, label, Path(value)


def html_path(path):
    folder = path.parent if path.stem == "index" else path.with_suffix("")
    return SITE / folder / "index.html"


def markdown(source, url):
    """Keep examples intact. Replace gallery controls with direct media links."""
    source = re.sub(r"\A---\n.*?\n---\n", "", source, flags=re.S)
    source = re.sub(r'^\?\?\? (?:info|example) "(.+)"\n((?:    .*\n|\n)*)',
                    lambda m: "### " + m[1] + "\n" + textwrap.dedent(m[2]), source, flags=re.M)
    blocks = re.split(r"(^ *```[^\n]*\n.*?^ *``` *$)", source, flags=re.M | re.S)
    for i in range(0, len(blocks), 2):
        s = blocks[i]
        s = re.sub(r'<span class="sf-label">.*?</span>', "", s)
        s = re.sub(r'^<div class="sf-playback".*$', '', s, flags=re.M)
        s = re.sub(r'<video [^>]*aria-label="([^"]+)"[^>]*src="([^"]+)".*?</video>',
                   r'[\1](\2)', s)
        s = re.sub(r'<a href="([^"]+)"><img alt="([^"]+)"[^>]*></a>', r'[\2](\1)', s)
        s = re.sub(r'<article><header>(.*?)</header>', r'- \1 —', s)
        s = re.sub(r'</?(?:article|div|output|small|span)\b[^>]*>|\{ \.[^}]+\}', '', s)
        s = re.sub(r'\]\(([^)\s]+)\)', lambda m: '](' + urljoin(url, m[1]) + ')', s)
        blocks[i] = re.sub(r'\n{3,}', '\n\n', s.replace('&nbsp;', ' '))
    return ''.join(blocks).strip() + '\n'


def add_links(page, path, url):
    html = page.read_text(encoding="utf-8")
    relative = os.path.relpath(SITE / path, page.parent).replace(os.sep, '/')
    index = os.path.relpath(SITE / "llms.txt", page.parent).replace(os.sep, '/')
    # Replace our own additions on incremental builds.
    html = re.sub(r'<!--sf-md-->.*?<!--/sf-md-->', '', html)
    alt = f'<link rel="alternate" type="text/markdown" href="{escape(url)}">'
    tools = (f'<p class="sf-doc-links"><a href="{relative}">Markdown</a> · '
             f'<a href="{index}">llms.txt</a></p>')
    for marker, addition in [("</head>", alt), ("</h1>", tools)]:
        if marker not in html:
            raise ValueError(f"{page} is missing {marker}")
        tag = f'<!--sf-md-->{addition}<!--/sf-md-->'
        html = html.replace(marker, tag + marker if marker == "</head>" else marker + tag, 1)
    page.write_text(html, encoding="utf-8")


def check_links(base, paths):
    """Check published Markdown links, media and section targets in rendered pages."""
    targets = {urljoin(base, p.as_posix()): html_path(p) for p in paths}
    ids = {url: set(re.findall(r' id="([^"]+)"', page.read_text(encoding="utf-8")))
           for url, page in targets.items()}
    errors = set()
    for path in paths:
        text = (SITE / path).read_text(encoding="utf-8")
        for link in re.findall(r'\]\(([^)\s]+)\)', text):
            if not link.startswith(base):
                continue
            url, _, fragment = link.partition("#")
            if not (SITE / unquote(url[len(base):])).is_file():
                errors.add(f"{path} links to missing {url}")
            elif fragment and url in targets and unquote(fragment) not in ids[url]:
                errors.add(f"{path} links to missing section {link}")
    if errors:
        raise ValueError("\n".join(sorted(errors)))


def publish_agent_files(base, paths, version, repo):
    examples = json.loads((ROOT / "scripts/docs_examples.json").read_text(encoding="utf-8"))
    sections = [f"# Showflow {version} documentation"]
    for path in paths:
        body = (SITE / path).read_text(encoding="utf-8")
        sections.append(f"Source: {urljoin(base, path.as_posix())}\n\n{body.strip()}")
    (SITE / "llms-full.txt").write_text("\n\n---\n\n".join(sections) + "\n", encoding="utf-8")

    guides = {row["guide"] for row in examples}
    missing = {p.as_posix() for p in paths if p.parent.name == "tutorials" and p.stem != "index"} - guides
    if missing or len(guides) != len(examples):
        raise ValueError(f"Missing or duplicate tutorial metadata. Missing: {missing}")
    for row in examples:
        path = Path(row["guide"])
        if path not in paths:
            raise ValueError(f"Unknown example guide: {path}")
        body = (SITE / path).read_text(encoding="utf-8")
        row["guide"] = urljoin(base, path.as_posix())
        row["title"] = body.splitlines()[0][2:]
        if row["script"]:
            script = ROOT / "examples" / row["script"]
            if not script.is_file():
                raise ValueError(f"Missing script: {script}")
            row["script"] = f"{repo}/blob/master/examples/{row['script']}"
        for output in row["outputs"]:
            if output not in body:
                raise ValueError(f"Missing expected output {output} in {path}")
    catalog = {"showflow": version, "python": ">=3.11,<3.14",
               "dependencies": ["FFmpeg", "FFprobe"], "examples": examples}
    (SITE / "examples.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")


def main():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    project = tomllib.loads((ROOT / "zensical.toml").read_text())["project"]
    base = project["site_url"]
    entries = list(pages(project["nav"]))
    paths = [path for _, _, path in entries]
    built = set(SITE.rglob("index.html"))
    expected = {html_path(path) for path in paths}
    if not paths or len(paths) != len(expected) or built != expected:
        raise ValueError(f"Check navigation for duplicates or missing pages: {built ^ expected}")
    index = ["# Showflow", "", "> " + project["site_description"], "",
             f"These docs describe Showflow {version}. Check the installed version with `showflow --version` and run `showflow doctor`. "
             "Start with Installation and Quickstart. For a recording task, read Setup and prompts "
             "and Verified recordings. Use live applications and verify the exported result."]
    index.extend(["", f"[All guides in one file]({base}llms-full.txt) · [Example metadata]({base}examples.json)"])
    previous = None
    for group, label, path in entries:
        if group != previous:
            index.extend(["", f"## {group}", ""])
            previous = group
        url = urljoin(base, path.as_posix())
        source = (DOCS / path).read_text(encoding="utf-8")
        text = markdown(source, url)
        if source.count("```") != text.count("```") or text.count("```") % 2:
            raise ValueError(f"Check code fences in {path}")
        if not text.startswith("# "):
            raise ValueError(f"Missing title in {path}")
        target = SITE / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        add_links(html_path(path), path, url)
        title = text.splitlines()[0][2:].strip()
        detail = f" — {title}" if title.casefold() != label.casefold() else ""
        index.append(f"- [{label}]({url}){detail}")
    (SITE / "llms.txt").write_text("\n".join(index) + "\n", encoding="utf-8")
    publish_agent_files(base, paths, version, project["repo_url"])
    check_links(base, paths)
    print(f"Verified {len(paths)} Markdown pages and llms.txt")


if __name__ == "__main__":
    main()
