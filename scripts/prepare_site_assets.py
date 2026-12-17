"""把源目录中的教材、游戏与模板同步到 MkDocs 的 docs_dir（assets）。

每个模板同时输出两份：
  - *.md   —— 供 MkDocs 渲染成带侧栏的正式页面；
  - *.html —— 供教材 HTML 中的相对链接直接点击（本地打开也有效）。
"""

from pathlib import Path
from shutil import copy2, copytree
import html as html_lib
import re

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "assets"
TEXTBOOK = ROOT / "HTML教材"
PROJECT_POOL = ROOT / "课程项目池"
EXPERIMENTS = ROOT / "文本处理系列实验"

GAMES = {
    "模块二_寻数大冒险.html": "m02_xunshu.html",
    "模块三_可复现流水线.html": "m03_liushuixian.html",
    "模块四_分词实体宾果.html": "m04_fenci.html",
    "模块五_修辞法庭.html": "m05_xiucifating.html",
    "模块六_关系织网.html": "m06_guanxizhiwang.html",
    "模块七_行迹绘图.html": "m07_xingjihuitu.html",
    "模块八_碑帖复活.html": "m08_beitiefuhuo.html",
    "模块九_本体拼装.html": "m09_bentipinzhuang.html",
    "模块十_模型审判.html": "m10_moxingshenpan.html",
}

# 只同步模板类 Markdown，不复制实验代码、字体与模型（体积约 56 MB）。
TEMPLATE_SETS = [
    (PROJECT_POOL, DOCS / "课程项目池", None),
    (
        EXPERIMENTS,
        DOCS / "文本处理系列实验",
        {"六维对照表模板.md", "轨迹与把关表模板.md"},
    ),
]


def inline(text: str) -> str:
    """行内格式：先转义，再处理链接、行内代码与粗体。"""
    text = html_lib.escape(text)

    def link(match):
        label, url = match.group(1), match.group(2)
        if url.endswith(".md"):
            url = url[:-3] + ".html"  # 指向同目录的静态副本
        return f'<a href="{url}">{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return text


def is_table_sep(line: str) -> bool:
    return bool(re.fullmatch(r"\|[\s:|-]+\|", line.strip()))


def md_to_html(md: str, title: str) -> str:
    """无第三方依赖的轻量 Markdown 渲染，覆盖模板使用的语法。"""
    lines = md.splitlines()
    out = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
            i += 1
            continue

        if stripped in ("---", "***", "___"):
            out.append("<hr>")
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < n and is_table_sep(lines[i + 1]):
            header = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append(
                "<table><thead><tr>"
                + "".join(f"<th>{inline(c)}</th>" for c in header)
                + "</tr></thead><tbody>"
            )
            for row in rows:
                out.append(
                    "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>"
                )
            out.append("</tbody></table>")
            continue

        if stripped.startswith(">"):
            parts = []
            while i < n and lines[i].strip().startswith(">"):
                parts.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(
                "<blockquote>"
                + "".join(f"<p>{inline(p)}</p>" for p in parts if p)
                + "</blockquote>"
            )
            continue

        if re.match(r"^\s*(?:[-*+]\s|\d+\.\s)", line):
            ordered = bool(re.match(r"^\s*\d+\.\s", line))
            tag = "ol" if ordered else "ul"
            items = []
            while i < n:
                current = lines[i]
                item = re.match(r"^\s*([-*+]|\d+\.)\s+(.*)$", current)
                if item:
                    body = item.group(2)
                    check = re.match(r"^\[([ xX])\]\s*(.*)$", body)
                    if check:
                        checked = " checked" if check.group(1).lower() == "x" else ""
                        body = f'<input type="checkbox" disabled{checked}> {inline(check.group(2))}'
                    else:
                        body = inline(body)
                    items.append(f"<li>{body}</li>")
                    i += 1
                elif current.strip() and current[:1] in (" ", "\t") and items:
                    items[-1] = items[-1][:-5] + " " + inline(current.strip()) + "</li>"
                    i += 1
                else:
                    break
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue

        paragraph = []
        while i < n and lines[i].strip() and not re.match(
            r"^\s*(?:#{1,4}\s|>|[-*+]\s|\d+\.\s|\||---\s*$)", lines[i].strip()
        ):
            paragraph.append(lines[i].strip())
            i += 1
        if paragraph:
            out.append("<p>" + "<br>".join(inline(p) for p in paragraph) + "</p>")
        else:
            i += 1

    style = (
        "body{font:16px/1.7 system-ui,'Microsoft YaHei',sans-serif;max-width:920px;"
        "margin:2rem auto;padding:0 1rem;color:#222}"
        "table{border-collapse:collapse;width:100%;margin:1rem 0}"
        "th,td{border:1px solid #ccd;padding:.4rem .6rem;vertical-align:top}"
        "th{background:#f2f6f7;text-align:left}"
        "blockquote{border-left:4px solid #0b7285;background:#f2f7f8;"
        "margin:1rem 0;padding:.5rem 1rem}"
        "blockquote p{margin:.3rem 0}"
        "code{background:#f2f4f6;padding:.1rem .3rem;border-radius:3px}"
        "input[type=checkbox]{margin-right:.4rem}"
        "h1,h2,h3{border-bottom:1px solid #e3e8ea;padding-bottom:.3rem}"
    )
    return (
        '<!doctype html>\n<html lang="zh">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>{html_lib.escape(title)}</title>\n<style>{style}</style>\n</head>\n"
        "<body>\n" + "\n".join(out) + "\n</body>\n</html>\n"
    )


def sync_templates(source: Path, destination: Path, only=None) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    count = 0
    for md in sorted(source.glob("*.md")):
        if only is not None and md.name not in only:
            continue
        copy2(md, destination / md.name)
        (destination / (md.stem + ".html")).write_text(
            md_to_html(md.read_text(encoding="utf-8"), md.stem), encoding="utf-8"
        )
        count += 1
    return count


copytree(TEXTBOOK, DOCS / "教材", dirs_exist_ok=True)
copytree(DOCS / "dsdh", DOCS / "assets" / "dsdh", dirs_exist_ok=True)
games_dir = DOCS / "games"
games_dir.mkdir(parents=True, exist_ok=True)
for source, destination in GAMES.items():
    copy2(TEXTBOOK / source, games_dir / destination)

counts = [sync_templates(src, dst, only) for src, dst, only in TEMPLATE_SETS]
print(
    "Prepared HTML textbook, games, image assets and "
    f"{sum(counts)} templates ({', '.join(str(c) for c in counts)} per set) for MkDocs."
)
