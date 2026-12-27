"""Static Markdown blog builder for the research portfolio."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import shutil
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import quote

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

try:
    from pygments import highlight  # type: ignore
    from pygments.formatters import HtmlFormatter  # type: ignore
    from pygments.lexers import TextLexer, get_lexer_by_name  # type: ignore
except ImportError:  # pragma: no cover
    highlight = None
    HtmlFormatter = None
    TextLexer = None
    get_lexer_by_name = None


SITE_URL = "https://vrushabhd1.github.io"
AUTHOR_NAME = "Vrushabh Donge"
FONTS_LINK = (
    "https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600"
    "&family=Plus+Jakarta+Sans:wght@400;500;600;700"
    "&family=Space+Grotesk:wght@500;600;700&display=swap"
)
KATEX_VERSION = "0.16.11"


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if val.lower() in {"true", "yes"}:
        return True
    if val.lower() in {"false", "no"}:
        return False
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [item.strip().strip("\"'") for item in inner.split(",") if item.strip()]
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    return val


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    normalized = text.replace("\r\n", "\n").lstrip("\ufeff")
    match = re.match(r"^---\n(.*?)\n---\n?(.*)$", normalized, flags=re.DOTALL)
    if not match:
        return {}, normalized

    raw_meta, body = match.group(1), match.group(2)
    meta: dict[str, Any] = {}
    if yaml is not None:
        loaded = yaml.safe_load(raw_meta)
        if isinstance(loaded, dict):
            meta = loaded
    else:
        for line in raw_meta.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or ":" not in stripped:
                continue
            key, value = stripped.split(":", 1)
            meta[key.strip()] = parse_scalar(value)
    return meta, body


def normalize_date(value: Any) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str) and value.strip():
        clean = value.strip()[:10]
        try:
            return dt.date.fromisoformat(clean)
        except ValueError:
            pass
    return dt.date.today()


def render_code_block(lang: str, code: str) -> str:
    clean_lang = re.sub(r"[^a-zA-Z0-9_+-]", "", lang.strip().lower())
    label = html.escape(clean_lang or "code")
    rendered = html.escape(code)

    if highlight is not None and HtmlFormatter is not None and get_lexer_by_name is not None:
        try:
            lexer = get_lexer_by_name(clean_lang) if clean_lang else TextLexer()
        except Exception:
            lexer = TextLexer()
        formatter = HtmlFormatter(nowrap=True, cssclass="codehilite")
        rendered = highlight(code, lexer, formatter).rstrip("\n")

    lang_class = f" language-{clean_lang}" if clean_lang else ""
    return (
        f'<div class="code-block">'
        f'<div class="code-head"><span>{label}</span>'
        f'<button class="code-copy" type="button" data-copy-code>Copy</button></div>'
        f'<pre><code class="codehilite{lang_class}">{rendered}</code></pre>'
        f"</div>"
    )


def format_inline(text: str, placeholders: dict[str, str]) -> str:
    escaped = html.escape(text, quote=False)
    escaped = escaped.replace("\\$", "&#36;")

    def repl_img(m: re.Match[str]) -> str:
        alt = html.escape(m.group(1), quote=True)
        src = html.escape(m.group(2).strip(), quote=True)
        return f'<img src="{src}" alt="{alt}" loading="lazy">'

    def repl_link(m: re.Match[str]) -> str:
        label = m.group(1)
        href = html.escape(m.group(2).strip(), quote=True)
        attrs = ' target="_blank" rel="noopener"' if href.startswith(("http://", "https://")) else ""
        return f'<a href="{href}"{attrs}>{label}</a>'

    escaped = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, escaped)
    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, escaped)
    escaped = re.sub(r"\*\*([^\n*](?:.*?[^\n*])?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^\n*](?:.*?[^\n*])?)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"~~([^\n~](?:.*?[^\n~])?)~~", r"<del>\1</del>", escaped)

    for key, value in placeholders.items():
        if key in escaped:
            escaped = escaped.replace(key, value)
    return escaped


def parse_markdown(markdown_text: str) -> tuple[str, list[dict[str, Any]], bool, int]:
    text = markdown_text.replace("\r\n", "\n")
    block_placeholders: dict[str, str] = {}
    inline_placeholders: dict[str, str] = {}
    has_math = False
    counter = 0

    def next_token(prefix: str) -> str:
        nonlocal counter
        counter += 1
        return f"@@{prefix}_{counter}@@"

    # 1. Extract fenced code blocks
    def extract_fenced(m: re.Match[str]) -> str:
        token = next_token("CODEBLOCK")
        block_placeholders[token] = render_code_block(m.group(1) or "", m.group(2).rstrip("\n"))
        return f"\n\n{token}\n\n"

    text = re.sub(r"```([a-zA-Z0-9_+-]*)[ \t]*\n(.*?)```", extract_fenced, text, flags=re.DOTALL)

    # 2. Extract inline code spans before math so $ inside `...` is ignored
    def extract_inline_code(m: re.Match[str]) -> str:
        token = next_token("INLINECODE")
        inline_placeholders[token] = f"<code>{html.escape(m.group(1))}</code>"
        return token

    text = re.sub(r"`([^`\n]+)`", extract_inline_code, text)

    # 3. Extract display math $$...$$ and inline math $...$
    def extract_display_math(m: re.Match[str]) -> str:
        nonlocal has_math
        has_math = True
        token = next_token("MATHBLOCK")
        expr = html.escape(m.group(1).strip(), quote=False)
        block_placeholders[token] = f'<div class="math-display">\\[\n{expr}\n\\]</div>'
        return f"\n\n{token}\n\n"

    text = re.sub(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$", extract_display_math, text, flags=re.DOTALL)

    def extract_inline_math(m: re.Match[str]) -> str:
        nonlocal has_math
        has_math = True
        token = next_token("MATHINLINE")
        expr = html.escape(m.group(1), quote=False)
        inline_placeholders[token] = f"\\({expr}\\)"
        return token

    text = re.sub(r"(?<!\\)\$(?!\s)([^$\n]*?\S)(?<!\\)\$", extract_inline_math, text)

    # 4. Block parsing
    lines = text.split("\n")
    out: list[str] = []
    toc: list[dict[str, Any]] = []
    used_ids: Counter[str] = Counter()
    i = 0
    n = len(lines)

    def unique_id(heading_text: str) -> str:
        base = slugify(re.sub(r"@@[A-Z]+_\d+@@", "", heading_text))
        used_ids[base] += 1
        return base if used_ids[base] == 1 else f"{base}-{used_ids[base]}"

    def is_table_sep(line: str) -> bool:
        stripped = line.strip()
        if "|" not in stripped:
            return False
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        return bool(cells) and all(re.match(r"^:?-{3,}:?$", c) for c in cells)

    def split_row(line: str) -> list[str]:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped in block_placeholders:
            out.append(block_placeholders[stripped])
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^(?:[-*_]\s*){3,}$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Heading
        h_match = re.match(r"^(#{1,4})\s+(.+?)\s*#*$", stripped)
        if h_match:
            level = len(h_match.group(1))
            raw_title = h_match.group(2)
            hid = unique_id(raw_title)
            rendered_title = format_inline(raw_title, inline_placeholders)
            plain_title = re.sub(r"<[^>]+>", "", rendered_title)
            if level in (2, 3):
                toc.append({"level": level, "id": hid, "text": plain_title})
            out.append(f'<h{level} id="{hid}">{rendered_title}</h{level}>')
            i += 1
            continue

        # Standalone image figure
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if img_match:
            caption = format_inline(img_match.group(1), inline_placeholders)
            src = html.escape(img_match.group(2).strip(), quote=True)
            alt = html.escape(img_match.group(1), quote=True)
            fig_cap = f"<figcaption>{caption}</figcaption>" if img_match.group(1).strip() else ""
            out.append(f'<figure class="post-figure"><img src="{src}" alt="{alt}" loading="lazy">{fig_cap}</figure>')
            i += 1
            continue

        # Callout or blockquote
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            callout_match = (
                re.match(r"^\[!(NOTE|TIP|IMPORTANT|WARNING)\]\s*(.*)$", quote_lines[0], flags=re.IGNORECASE)
                if quote_lines
                else None
            )
            if callout_match:
                kind = callout_match.group(1).lower()
                first_rest = callout_match.group(2).strip()
                body_lines = ([first_rest] if first_rest else []) + quote_lines[1:]
                body_html = "".join(
                    f"<p>{format_inline(p.strip(), inline_placeholders)}</p>"
                    for p in "\n".join(body_lines).split("\n\n")
                    if p.strip()
                )
                out.append(
                    f'<aside class="callout callout-{kind}">'
                    f'<p class="callout-title">{kind.title()}</p>{body_html}</aside>'
                )
            else:
                body_html = "".join(
                    f"<p>{format_inline(p.strip(), inline_placeholders)}</p>"
                    for p in "\n".join(quote_lines).split("\n\n")
                    if p.strip()
                )
                out.append(f"<blockquote>{body_html}</blockquote>")
            continue

        # Pipe table
        if "|" in stripped and i + 1 < n and is_table_sep(lines[i + 1]):
            headers = split_row(lines[i])
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i].strip() and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{format_inline(c, inline_placeholders)}</th>" for c in headers)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{format_inline(c, inline_placeholders)}</td>" for c in r) + "</tr>"
                for r in rows
            )
            out.append(f'<div class="table-wrap"><table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table></div>')
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                item_text = re.sub(r"^[-*]\s+", "", lines[i].strip())
                items.append(f"<li>{format_inline(item_text, inline_placeholders)}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                item_text = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{format_inline(item_text, inline_placeholders)}</li>")
                i += 1
            out.append(f"<ol>{''.join(items)}</ol>")
            continue

        # Paragraph
        para_lines: list[str] = []
        while i < n:
            cur = lines[i].strip()
            if (
                not cur
                or cur in block_placeholders
                or re.match(r"^#{1,4}\s+", cur)
                or cur.startswith(">")
                or re.match(r"^[-*]\s+", cur)
                or re.match(r"^\d+\.\s+", cur)
                or re.match(r"^(?:[-*_]\s*){3,}$", cur)
                or re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", cur)
                or ("|" in cur and i + 1 < n and is_table_sep(lines[i + 1]))
            ):
                break
            para_lines.append(cur)
            i += 1
        if para_lines:
            out.append(f'<p>{format_inline(" ".join(para_lines), inline_placeholders)}</p>')

    body_html = "\n".join(out)
    for key, value in block_placeholders.items():
        body_html = body_html.replace(key, value)

    plain_words = re.sub(r"```.*?```", " ", markdown_text, flags=re.DOTALL)
    plain_words = re.sub(r"[^\w\s-]", " ", plain_words)
    word_count = len(plain_words.split())
    return body_html, toc, has_math, word_count


def render_head(
    *,
    title: str,
    description: str,
    canonical_url: str,
    asset_prefix: str,
    og_type: str = "website",
    has_math: bool = False,
) -> str:
    katex_head = ""
    if has_math:
        katex_base = f"https://cdn.jsdelivr.net/npm/katex@{KATEX_VERSION}/dist"
        katex_head = (
            f'  <link rel="stylesheet" href="{katex_base}/katex.min.css" crossorigin="anonymous">\n'
            f'  <script defer src="{katex_base}/katex.min.js" crossorigin="anonymous"></script>\n'
            f'  <script defer src="{katex_base}/contrib/auto-render.min.js" crossorigin="anonymous"></script>\n'
            f"  <script>\n"
            f"    document.addEventListener('DOMContentLoaded', () => {{\n"
            f"      if (typeof renderMathInElement === 'function') {{\n"
            f"        renderMathInElement(document.body, {{\n"
            f"          delimiters: [\n"
            f"            {{ left: '\\\\[', right: '\\\\]', display: true }},\n"
            f"            {{ left: '\\\\(', right: '\\\\)', display: false }}\n"
            f"          ],\n"
            f"          throwOnError: false\n"
            f"        }});\n"
            f"      }}\n"
            f"    }});\n"
            f"  </script>\n"
        )

    return f"""<!doctype html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{html.escape(description, quote=True)}">
  <meta name="theme-color" content="#06140f">
  <link rel="canonical" href="{html.escape(canonical_url, quote=True)}">
  <meta property="og:title" content="{html.escape(title, quote=True)}">
  <meta property="og:description" content="{html.escape(description, quote=True)}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:url" content="{html.escape(canonical_url, quote=True)}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="{FONTS_LINK}" rel="stylesheet">
  <script>
    (() => {{
      try {{
        const saved = localStorage.getItem('vd-theme');
        const theme = saved === 'light' ? 'light' : 'dark';
        document.documentElement.dataset.theme = theme;
        const meta = document.querySelector('meta[name="theme-color"]');
        if (meta) meta.setAttribute('content', theme === 'light' ? '#f5f8f2' : '#06140f');
      }} catch {{}}
    }})();
  </script>
  <link rel="icon" href="{asset_prefix}favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="{asset_prefix}styles.css">
  <script src="{asset_prefix}script.js" defer></script>
{katex_head}  <title>{html.escape(title)}</title>
</head>"""


def render_header(root_prefix: str, blogs_href: str, is_hub: bool) -> str:
    blogs_attrs = ' class="is-active" aria-current="page"' if is_hub else ' class="is-active"'
    return f"""  <a class="skip-link" href="#main">Skip to content</a>

  <header class="site-header" data-header>
    <div class="scroll-progress" aria-hidden="true"><span data-scroll-progress></span></div>
    <a class="brand" href="{root_prefix}#top" aria-label="Vrushabh Donge, home">
      <span class="brand-mark">VD</span>
      <span class="brand-copy"><strong>Vrushabh Donge</strong><small>Research portfolio</small></span>
    </a>
    <nav class="site-nav" id="site-nav" aria-label="Primary navigation">
      <a href="{root_prefix}#work">Work</a>
      <a href="{root_prefix}#research">Research</a>
      <a href="{root_prefix}#publications">Publications</a>
      <a href="{root_prefix}#journey">Journey</a>
      <a href="{blogs_href}"{blogs_attrs}>Blogs</a>
      <a class="nav-contact" href="{root_prefix}#contact">Connect</a>
    </nav>
    <div class="header-actions">
      <button class="theme-toggle" type="button" data-theme-toggle aria-label="Switch to light mode" aria-pressed="false" title="Toggle theme">
        <svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="4"/>
          <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>
        </svg>
        <svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>
        </svg>
      </button>
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav">
        <span></span><span></span><span></span><span class="sr-only">Open navigation</span>
      </button>
    </div>
  </header>"""


def render_footer(root_prefix: str) -> str:
    return f"""  <footer class="site-footer">
    <div><span class="brand-mark small">VD</span><p>AI, control &amp; energy systems.<br>Oak Ridge, Tennessee.</p></div>
    <div class="footer-links"><a href="https://www.webofscience.com/wos/author/record/AFN-3353-2022" target="_blank" rel="noopener">Web of Science</a><a href="https://www.researchgate.net/profile/Vrushabh-Donge" target="_blank" rel="noopener">ResearchGate</a><a href="{root_prefix}assets/vrushabh-donge-cv.pdf" target="_blank" rel="noopener">CV</a></div>
    <p class="copyright">© <span data-year></span> Vrushabh Donge</p>
  </footer>"""


def render_hub_page(posts: list[dict[str, Any]]) -> str:
    head = render_head(
        title="Blogs — Vrushabh Donge",
        description="Essays and technical notes on grid modernization, learning-based control, optimization, and power-electronics reliability.",
        canonical_url=f"{SITE_URL}/blogs/",
        asset_prefix="../",
    )
    header = render_header(root_prefix="../", blogs_href="./", is_hub=True)
    footer = render_footer(root_prefix="../")

    if posts:
        tag_counts: Counter[str] = Counter()
        for post in posts:
            for tag in post["tags"]:
                tag_counts[tag] += 1

        filter_buttons = [
            f'<button class="filter-button active" type="button" data-blog-filter="all" aria-pressed="true">All <span>{len(posts)}</span></button>'
        ]
        for tag, count in sorted(tag_counts.items(), key=lambda kv: (-kv[1], kv[0].lower())):
            filter_buttons.append(
                f'<button class="filter-button" type="button" data-blog-filter="{html.escape(tag.lower(), quote=True)}" aria-pressed="false">'
                f"{html.escape(tag)} <span>{count}</span></button>"
            )

        cards_html: list[str] = []
        for post in posts:
            tags_lower = "|".join(t.lower() for t in post["tags"])
            search_blob = html.escape(
                f"{post['title']} {post['summary']} {' '.join(post['tags'])} {post['date_display']}".lower(),
                quote=True,
            )
            draft_badge = '<span class="draft-badge">Draft preview</span>' if post["draft"] else ""
            tag_pills = "".join(f"<li>{html.escape(t)}</li>" for t in post["tags"])
            cards_html.append(
                f'        <article class="blog-card reveal" data-tags="{html.escape(tags_lower, quote=True)}" data-search="{search_blob}">\n'
                f'          <div class="blog-meta"><span>{post["date_display"]}</span><span>{post["read_time"]}</span>{draft_badge}</div>\n'
                f'          <h2><a href="{post["slug"]}/">{html.escape(post["title"])}</a></h2>\n'
                f'          <p>{html.escape(post["summary"])}</p>\n'
                f'          <div class="blog-card-foot">\n'
                f'            <ul class="blog-tags" aria-label="Topics">{tag_pills}</ul>\n'
                f'            <a class="blog-read-link" href="{post["slug"]}/">Read article →</a>\n'
                f"          </div>\n"
                f"        </article>"
            )

        body_section = f"""      <div class="blog-tools reveal">
        <div class="filter-group" role="group" aria-label="Filter articles by topic">
          {''.join(filter_buttons)}
        </div>
        <label class="publication-search"><span class="sr-only">Search articles</span><input type="search" id="blog-search" placeholder="Search title, topic, or keyword"><i aria-hidden="true"></i></label>
      </div>

      <div class="blog-list" aria-live="polite">
{chr(10).join(cards_html)}
        <p class="no-results" data-blog-empty hidden>No articles match that search.</p>
      </div>"""
    else:
        body_section = """      <div class="blog-empty-state reveal">
        <p class="case-meta">Coming soon</p>
        <h2>First articles are in preparation.</h2>
        <p>This space will collect field notes, walkthroughs, and research perspectives on distribution grid coordination, learning-based control, and power-electronics reliability.</p>
        <ul class="tag-list" aria-label="Upcoming topics">
          <li>Grid Modernization</li>
          <li>Learning-Based Control</li>
          <li>Power-Electronics Reliability</li>
          <li>Systems Perspective</li>
        </ul>
      </div>"""

    return f"""{head}
<body>
{header}

  <main id="main">
    <section class="section blog-hero" aria-labelledby="blogs-title">
      <div class="publication-head reveal">
        <div class="section-heading compact">
          <p class="eyebrow"><span></span> Writing &amp; research notes</p>
          <h1 id="blogs-title">Ideas on learning, control, and the modern grid.</h1>
          <p class="blog-intro">Long-form notes connecting dynamical systems, optimization, and practical energy engineering.</p>
        </div>
        <div class="publication-links">
          <a href="feed.xml">RSS feed</a>
          <a href="../#publications">Publications</a>
        </div>
      </div>

{body_section}
    </section>
  </main>

{footer}
</body>
</html>
"""


def render_article_page(
    post: dict[str, Any],
    prev_post: dict[str, Any] | None,
    next_post: dict[str, Any] | None,
) -> str:
    canonical = f"{SITE_URL}/blogs/{post['slug']}/"
    head = render_head(
        title=f"{post['title']} — Vrushabh Donge",
        description=post["summary"] or post["title"],
        canonical_url=canonical,
        asset_prefix="../../",
        og_type="article",
        has_math=post["has_math"],
    )
    header = render_header(root_prefix="../../", blogs_href="../", is_hub=False)
    footer = render_footer(root_prefix="../../")

    toc = post["toc"]
    has_toc = len(toc) >= 2
    toc_html = ""
    if has_toc:
        toc_links = "\n".join(
            f'            <li class="toc-l{item["level"]}"><a href="#{item["id"]}">{html.escape(item["text"])}</a></li>'
            for item in toc
        )
        toc_html = f"""        <aside class="article-toc" data-toc aria-label="Table of contents">
          <p class="toc-title">On this page</p>
          <ul>
{toc_links}
          </ul>
        </aside>"""

    draft_badge = '<span class="draft-badge">Draft preview</span>' if post["draft"] else ""
    tag_pills = "".join(f"<li>{html.escape(t)}</li>" for t in post["tags"])
    linkedin_url = f"https://www.linkedin.com/sharing/share-offsite/?url={quote(canonical, safe='')}"

    adjacent_cards: list[str] = []
    if prev_post:
        adjacent_cards.append(
            f'          <a class="adjacent-card" href="../{prev_post["slug"]}/"><span>← Newer</span><strong>{html.escape(prev_post["title"])}</strong></a>'
        )
    if next_post:
        adjacent_cards.append(
            f'          <a class="adjacent-card next" href="../{next_post["slug"]}/"><span>Older →</span><strong>{html.escape(next_post["title"])}</strong></a>'
        )
    adjacent_html = (
        f'\n        <nav class="article-adjacent" aria-label="Adjacent articles">\n{chr(10).join(adjacent_cards)}\n        </nav>'
        if adjacent_cards
        else ""
    )

    layout_class = "article-layout has-toc" if has_toc else "article-layout"

    return f"""{head}
<body>
{header}

  <main id="main">
    <article class="section article-section" aria-labelledby="article-title">
      <header class="article-header reveal">
        <a class="article-back" href="../">← All articles</a>
        <div class="blog-meta">
          <time datetime="{post['date_iso']}">{post['date_display']}</time>
          <span>{post['read_time']}</span>
          {draft_badge}
        </div>
        <h1 id="article-title">{html.escape(post['title'])}</h1>
        <p class="article-summary">{html.escape(post['summary'])}</p>
        <ul class="tag-list" aria-label="Topics">{tag_pills}</ul>
      </header>

      <div class="{layout_class}">
        <div class="prose">
{post['body_html']}
        </div>
{toc_html}
      </div>

      <footer class="article-footer">
        <div class="article-share">
          <button class="button button-secondary" type="button" data-copy-url>Copy link</button>
          <a class="button button-secondary" href="{linkedin_url}" target="_blank" rel="noopener">Share on LinkedIn</a>
          <a class="article-back-bottom" href="../">← Back to all blogs</a>
        </div>{adjacent_html}
      </footer>
    </article>
  </main>

{footer}
</body>
</html>
"""


def build_rss(posts: list[dict[str, Any]], out_path: Path) -> None:
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = f"{AUTHOR_NAME} — Research Blog"
    ET.SubElement(channel, "link").text = f"{SITE_URL}/blogs/"
    ET.SubElement(channel, "description").text = (
        "Essays and technical notes on grid modernization, learning-based control, and power-electronics reliability."
    )
    ET.SubElement(channel, "language").text = "en-us"

    for post in posts:
        if post["draft"]:
            continue
        item = ET.SubElement(channel, "item")
        link = f"{SITE_URL}/blogs/{post['slug']}/"
        ET.SubElement(item, "title").text = post["title"]
        ET.SubElement(item, "link").text = link
        ET.SubElement(item, "guid").text = link
        ET.SubElement(item, "pubDate").text = dt.datetime.combine(
            post["date"], dt.time(12, 0), tzinfo=dt.timezone.utc
        ).strftime("%a, %d %b %Y %H:%M:%S +0000")
        ET.SubElement(item, "description").text = post["summary"] or post["title"]

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    tree.write(out_path, encoding="utf-8", xml_declaration=True)


def build_site(include_drafts: bool = False) -> None:
    root = Path(__file__).resolve().parent.parent
    posts_dir = root / "posts"
    out_dir = root / "dist" / "blogs"

    out_dir.mkdir(parents=True, exist_ok=True)
    for child in out_dir.iterdir():
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            child.unlink(missing_ok=True)

    assets_src = posts_dir / "assets"
    if assets_src.is_dir():
        shutil.copytree(assets_src, out_dir / "assets", dirs_exist_ok=True)

    posts: list[dict[str, Any]] = []
    if posts_dir.is_dir():
        for md_path in sorted(posts_dir.glob("*.md")):
            raw = md_path.read_text(encoding="utf-8")
            meta, body = parse_frontmatter(raw)
            is_draft = bool(meta.get("draft", False))
            if is_draft and not include_drafts:
                continue

            stem_no_date = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", md_path.stem)
            slug = slugify(str(meta.get("slug") or stem_no_date))
            title = str(meta.get("title") or stem_no_date.replace("-", " ").title()).strip()
            post_date = normalize_date(meta.get("date"))
            raw_tags = meta.get("tags") or ["Notes"]
            tags = [str(t).strip() for t in raw_tags if str(t).strip()] if isinstance(raw_tags, list) else [str(raw_tags)]
            summary = str(meta.get("summary") or "").strip()

            body_html, toc, detected_math, word_count = parse_markdown(body)
            has_math = bool(meta.get("math", False)) or detected_math
            minutes = max(1, round(word_count / 210))

            posts.append(
                {
                    "slug": slug,
                    "title": title,
                    "date": post_date,
                    "date_iso": post_date.isoformat(),
                    "date_display": f"{post_date.strftime('%b')} {post_date.day}, {post_date.year}",
                    "tags": tags,
                    "summary": summary,
                    "draft": is_draft,
                    "has_math": has_math,
                    "toc": toc,
                    "body_html": body_html,
                    "read_time": f"{minutes} min read",
                }
            )

    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)

    (out_dir / "index.html").write_text(render_hub_page(posts), encoding="utf-8")
    build_rss(posts, out_dir / "feed.xml")

    for idx, post in enumerate(posts):
        post_dir = out_dir / post["slug"]
        post_dir.mkdir(parents=True, exist_ok=True)
        prev_post = posts[idx - 1] if idx > 0 else None
        next_post = posts[idx + 1] if idx + 1 < len(posts) else None
        (post_dir / "index.html").write_text(
            render_article_page(post, prev_post, next_post), encoding="utf-8"
        )

    mode_label = "including drafts" if include_drafts else "production"
    print(f"Built {len(posts)} post(s) ({mode_label}) -> {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build static blog pages from Markdown posts.")
    parser.add_argument("--drafts", action="store_true", help="Include posts marked draft: true.")
    args = parser.parse_args()
    build_site(include_drafts=args.drafts)


if __name__ == "__main__":
    main()
