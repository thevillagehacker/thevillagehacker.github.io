#!/usr/bin/env python3
"""
md_to_post.py — Convert Markdown writeups into publish-ready blog posts
for thevillagehacker.github.io.

Why this exists
---------------
Your posts share the same chrome (nav, fonts, highlight.js, site.js atmosphere).
Write content in Markdown + YAML front matter; this script emits a full HTML
page under posts/ that matches the live black + red cyber site template, and
(by default) registers a hyperlink card on blog.html.

Current site features baked into the template
---------------------------------------------
  - Black + red cyber theme (theme-color, fallbacks, accent tokens)
  - style.css: post typography, terminal-style code windows (scrollable)
  - site.js: cyber neural mesh atmosphere, nav clock, HTTP req/res highlighter
  - highlight.js: generic language highlighting (HTTP bodies get JSON/XML boost
    from site.js when the block is auto-detected as request/response)
  - Shared landing nav (Home · Blog · Writeups) + advisory banner + meta header
  - blog.html tiles use global CSS only (assets/css/style.css) for desktop+mobile;
    publish never injects mobile CSS into HTML

Usage
-----
  # Convert + write on blog.html (default)
  python tools/md_to_post.py drafts/my-writeup.md

  # Convert only (do not touch blog.html)
  python tools/md_to_post.py drafts/my-writeup.md --no-blog

  # Custom output path
  python tools/md_to_post.py draft.md -o posts/My_New_Post.html

  # Preview HTML body only (no full page)
  python tools/md_to_post.py draft.md --body-only --no-blog

  # Print a blog.html list-item snippet to paste
  python tools/md_to_post.py draft.md --blog-snippet --no-blog

  # Dry-run: print path + metadata + blog action, write nothing
  python tools/md_to_post.py draft.md --dry-run

Markdown front matter (YAML between --- lines)
----------------------------------------------
  ---
  title: NGINX Rift: ...
  description: Short SEO blurb
  banner: NGINX RIFT: ...          # advisory strip (defaults to title uppercased)
  tag: WEB APPLICATION SECURITY    # red cyber cve-tag + research-cve on blog card
  subtitle: NGINX // RCE           # under the H1
  platform: Web Application
  researcher: Naveen Jagadeesan
  published: 2026-07-10            # YYYY-MM-DD (default: today)
  slug: nginx-rift                 # output filename stem (default: from title)
  severity: critical               # critical | high | lab | medium (blog badge)
  target: NGINX // HTTP // RCE     # research-target line for blog listing
  ---

Body is standard Markdown. Fenced code blocks become highlight.js-ready markup.

HTTP request / response fences
------------------------------
  Prefer an explicit language tag so chrome labels stay correct:

    ```http
    POST /login HTTP/1.1
    Host: target.example
    ...
    ```

    ```http
    HTTP/1.1 200 OK
    Content-Type: application/json
    ...
    ```

  Aliases also accepted: http, https, request, response, req, res.
  Plain ```text / ```plaintext blocks that *look* like HTTP are auto-promoted
  to language-http during conversion (site.js also re-detects at runtime).

Images: ![alt](../assets/images/...) or relative paths under assets/.

Dependencies
------------
  pip install -r tools/requirements.txt
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

try:
    import markdown
    from markdown.extensions.fenced_code import FencedCodeExtension
    from markdown.extensions.tables import TableExtension
    from markdown.extensions.toc import TocExtension
    from markdown.extensions.sane_lists import SaneListExtension
except ImportError as exc:
    print(
        f"Missing dependency ({exc}).\n"
        "  python -m pip install -r tools/requirements.txt",
        file=sys.stderr,
    )
    sys.exit(1)

# Repo root = parent of tools/
ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "posts"
BLOG_HTML = ROOT / "blog.html"
DEFAULT_RESEARCHER = "Naveen Jagadeesan"
SITE_SUFFIX = "thevillagehacker"

# ---------------------------------------------------------------------------
# HTML shell — mirrors current post chrome
#   fonts · style.css (terminal code windows, post typography)
#   highlight.js · codehl.js (HTTP req/res values, shell tokens) · site.js
# ---------------------------------------------------------------------------

# NOTE: Asset URLs are root-absolute (/assets/...) so styles load when the site is
# served from the repo root (python -m http.server, GitHub Pages, Live Server at root).
# Relative ../assets paths break if the preview server root is the posts/ folder.
THEME_BOOT = (
    "<script>(function(){try{var t=localStorage.getItem('tvh_theme');"
    "if(t!=='light'&&t!=='dark')t='light';"
    "document.documentElement.setAttribute('data-theme',t);"
    "var m=document.querySelector('meta[name=\"theme-color\"]');"
    "if(m)m.setAttribute('content',t==='light'?'#ffffff':'#121318');"
    "}catch(e){document.documentElement.setAttribute('data-theme','light');}"
    "})();</script>"
)

POST_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover"/>
<meta name="theme-color" content="#ffffff"/>
{theme_boot}
<title>{title_html} — {site_suffix}</title>
<meta name="description" content="{description_html}"/>
<link rel="canonical" href="{canonical_url}"/>
<link rel="alternate" type="application/rss+xml" title="thevillagehacker research" href="https://thevillagehacker.com/rss.xml"/>
<meta property="og:type" content="article"/>
<meta property="og:site_name" content="thevillagehacker"/>
<meta property="og:url" content="{canonical_url}"/>
<meta property="og:title" content="{title_html} — {site_suffix}"/>
<meta property="og:description" content="{description_html}"/>
<meta property="og:image" content="{og_image}"/>
<meta property="og:image:alt" content="{og_image_alt}"/>
<meta property="article:published_time" content="{published_html}"/>
<meta name="twitter:card" content="summary_large_image"/>
<meta name="twitter:site" content="@thevillagehackr"/>
<meta name="twitter:title" content="{title_html} — {site_suffix}"/>
<meta name="twitter:description" content="{description_html}"/>
<meta name="twitter:image" content="{og_image}"/>
<script type="application/ld+json">{json_ld}</script>
<link rel="icon" href="/assets/images/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/images/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png" sizes="180x180">

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Poppins:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/css/style.css"/>
</head>

<body id="top" class="landing-page post-page">
<a class="skip-link" href="#main">Skip to content</a>

<nav class="top-nav landing-nav">
    <div class="nav-inner landing-nav-inner">
        <a href="/" class="nav-brand">
            <img class="nav-logo" src="/assets/images/favicon.svg" alt="thevillagehacker" width="32" height="32">
            <span class="status-dot" title="online"></span>
        </a>
        <div class="nav-right">
            <a href="/" class="nav-link">Home</a>
            <a href="/blog.html" class="nav-link nav-link-active">Blogs</a>
            <a href="/ctf.html" class="nav-link">CTF Writeups</a>
            <a href="/about.html" class="nav-link">About</a>
        </div>
    </div>
</nav>

<div class="container archive-container post-container" id="main">

<header class="post-header">
    <a class="post-back" href="/blog.html">Blogs</a>
    <div class="intel-kicker">
        <span class="pulse-ring"></span>
        <span>{kicker_html}</span>
    </div>
    <h1>{title_html}</h1>
    <p class="intel-lead post-dek">{subtitle_html}</p>
    <div class="post-meta">
        <span>{researcher_html}</span>
        <time datetime="{published_html}">{published_html}</time>
        <span>{platform_html}</span>
        <span>{severity_label_html}</span>
    </div>
    {facts_html}
</header>

<article>

{article_html}

</article>

<a class="back-to-top" href="#top">
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
        <path d="M6 14.5 12 8.5l6 6" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    <span>Back to top</span>
</a>

<footer class="landing-footer archive-footer">
    <span class="footer-left">© <span id="year"></span> thevillagehacker</span>
    <span class="footer-right"><a href="/blog.html">All posts</a></span>
</footer>

</div>

<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/languages/http.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/languages/powershell.min.js"></script>
<script src="/assets/js/codehl.js"></script>
<script src="/assets/js/site.js" defer></script>
</body>
</html>
"""

# Fence languages that map to language-http for the terminal chrome + highlighter
HTTP_LANG_ALIASES = {
    "http",
    "https",
    "request",
    "response",
    "req",
    "res",
    "httprequest",
    "httpresponse",
}

# Languages that may contain HTTP traffic and should be auto-promoted when detected
HTTP_PROMOTE_FROM = {
    "text",
    "plaintext",
    "txt",
    "plain",
}

HTTP_METHODS = (
    "GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS|CONNECT|TRACE|PRI"
)
RE_HTTP_REQUEST_LINE = re.compile(
    rf"^({HTTP_METHODS})\s+\S+",
    re.IGNORECASE | re.MULTILINE,
)
RE_HTTP_STATUS_LINE = re.compile(
    r"^HTTP/[0-9.]+",
    re.IGNORECASE | re.MULTILINE,
)
RE_CODE_BLOCK = re.compile(
    r"<pre><code(?:\s+class=\"([^\"]*)\")?>(.*?)</code></pre>",
    re.DOTALL | re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Front matter
# ---------------------------------------------------------------------------

FRONT_MATTER_RE = re.compile(
    r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z",
    re.DOTALL,
)


def parse_simple_yaml(block: str) -> dict[str, str]:
    """
    Minimal YAML subset for front matter (key: value lines).
    Supports quoted strings and multi-word values. No nested structures.
    """
    meta: dict[str, str] = {}
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        if (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            val = val[1:-1]
        meta[key] = val
    return meta


def parse_markdown_file(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    m = FRONT_MATTER_RE.match(text)
    if m:
        return parse_simple_yaml(m.group(1)), m.group(2).lstrip("\n")
    return {}, text


# ---------------------------------------------------------------------------
# Markdown → HTML
# ---------------------------------------------------------------------------

def md_to_html(md_body: str) -> str:
    extensions = [
        FencedCodeExtension(),
        TableExtension(),
        TocExtension(permalink=False),
        SaneListExtension(),
        "markdown.extensions.smarty",
        "markdown.extensions.attr_list",
    ]
    html_body = markdown.markdown(
        md_body,
        extensions=extensions,
        output_format="html5",
    )
    return postprocess_article_html(html_body)


def _first_line(text: str) -> str:
    return text.strip().split("\n", 1)[0].strip()


def looks_like_http(code_text: str) -> bool:
    """True when a fenced block starts like an HTTP request or response."""
    first = _first_line(html.unescape(code_text))
    if not first:
        return False
    if RE_HTTP_STATUS_LINE.match(first):
        return True
    if RE_HTTP_REQUEST_LINE.match(first):
        return True
    return False


def _lang_from_classes(classes: str) -> str | None:
    m = re.search(r"\blanguage-([a-zA-Z0-9_+-]+)\b", classes or "")
    return m.group(1).lower() if m else None


def _set_language_class(classes: str, lang: str) -> str:
    """Ensure class list has hljs + language-<lang>, replacing any prior language-*."""
    parts = [p for p in (classes or "").split() if p and not p.startswith("language-")]
    if "hljs" not in parts:
        parts.insert(0, "hljs")
    parts.append(f"language-{lang}")
    # de-dupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for p in parts:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return " ".join(out)


def normalize_code_block_classes(fragment: str) -> str:
    """
    Normalize fence language classes for highlight.js + site.js:

    - bare class="python" → language-python
    - http aliases (request, response, req, …) → language-http
    - auto-promote language-text/plaintext that looks like HTTP → language-http
    - ensure hljs class is present for terminal-window styling hooks
    """

    def repl(m: re.Match[str]) -> str:
        classes = m.group(1) or ""
        code = m.group(2)

        # Promote bare language tokens: class="python" → class="language-python"
        if classes and "language-" not in classes:
            bare = classes.strip().split()[0]
            if re.fullmatch(r"[a-zA-Z0-9_+-]+", bare):
                classes = f"language-{bare}"

        lang = _lang_from_classes(classes)

        # Explicit HTTP aliases from Markdown fences
        if lang in HTTP_LANG_ALIASES:
            classes = _set_language_class(classes, "http")
        elif lang is None and looks_like_http(code):
            classes = _set_language_class(classes, "http")
        elif lang in HTTP_PROMOTE_FROM and looks_like_http(code):
            classes = _set_language_class(classes, "http")
        elif lang:
            classes = _set_language_class(classes, lang)
        else:
            # untagged fence — keep as plaintext but still add hljs for chrome
            classes = _set_language_class(classes, "plaintext")

        return f'<pre><code class="{classes}">{code}</code></pre>'

    return RE_CODE_BLOCK.sub(repl, fragment)


def wrap_code_windows(fragment: str) -> str:
    """Wrap each fenced block in a labeled code window."""

    def repl(m: re.Match[str]) -> str:
        classes = m.group(1) or ""
        lang = _lang_from_classes(classes) or "text"
        if lang == "plaintext":
            lang = "text"
        label = html.escape(lang, quote=True)
        return (
            f'<div class="code-window" data-lang="{label}">'
            f'<pre><code class="{classes}">{m.group(2)}</code></pre>'
            f"</div>"
        )

    return RE_CODE_BLOCK.sub(repl, fragment)


def postprocess_article_html(fragment: str) -> str:
    """
    - Map ```lang fences to highlight.js classes (language-xxx)
    - Promote HTTP traffic fences to language-http
    - Wrap bare <img> in <figure class="post-shot"> when not already in one
    - Normalize image paths to root-absolute /assets/...
    """
    # Normalize asset URLs to site-root absolute paths
    def fix_src(m: re.Match[str]) -> str:
        src = m.group(1)
        if src.startswith("../assets/"):
            src = src[2:]  # -> /assets/...
        elif src.startswith("assets/"):
            src = "/" + src
        elif src.startswith("./assets/"):
            src = src[1:]
        return f'src="{src}"'

    fragment = re.sub(r'src="([^"]+)"', fix_src, fragment)

    # Code fences → hljs / language-http / language-*
    fragment = normalize_code_block_classes(fragment)
    fragment = wrap_code_windows(fragment)

    fragment = fragment.replace("<table>", '<div class="table-wrap"><table>')
    fragment = fragment.replace("</table>", "</table></div>")

    # Only wrap <p><img ...></p> patterns common from markdown images.
    # figure.post-shot gets macOS-style centered drop shadow via style.css
    fragment = re.sub(
        r"<p>\s*(<img\b[^>]*>)\s*</p>",
        lambda m: f'<figure class="post-shot">\n    {m.group(1)}\n</figure>',
        fragment,
    )

    # Ensure existing <figure> wrappers get the presentation class
    fragment = re.sub(
        r"<figure(?![^>]*\bpost-shot\b)([^>]*)>",
        r'<figure class="post-shot"\1>',
        fragment,
    )

    return fragment.strip() + "\n"


# ---------------------------------------------------------------------------
# Metadata helpers
# ---------------------------------------------------------------------------

def slugify(title: str) -> str:
    s = title.strip().lower()
    s = re.sub(r"['’]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = s.strip("-")
    return s or "post"


def severity_tag_class(severity: str) -> tuple[str, str]:
    s = (severity or "critical").strip().lower()
    if s in ("lab", "medium", "info"):
        return "tag-medium", "LAB" if s == "lab" else s.upper()
    if s == "high":
        return "tag-high", "HIGH"
    return "tag-critical", "CRITICAL"


def resolve_meta(raw: dict[str, str], md_path: Path) -> dict[str, str]:
    title = raw.get("title") or md_path.stem.replace("-", " ").replace("_", " ").title()
    published = raw.get("published") or date.today().isoformat()
    year = published[:4] if re.match(r"\d{4}", published) else str(date.today().year)
    slug = raw.get("slug") or slugify(title)
    # sanitize slug for filesystem
    slug = re.sub(r"[^\w.\-]+", "_", slug).strip("._") or "post"

    banner = raw.get("banner") or title.upper()
    description = raw.get("description") or f"Security research: {title}"
    tag = raw.get("tag") or raw.get("cve_tag") or "SECURITY RESEARCH"
    subtitle = raw.get("subtitle") or ""
    platform = raw.get("platform") or "Web Application"
    researcher = raw.get("researcher") or DEFAULT_RESEARCHER
    severity = raw.get("severity") or "critical"
    target = raw.get("target") or subtitle or tag
    kind = (raw.get("kind") or "").strip().lower()
    if kind not in ("original", "advisory"):
        kind = ""
    finding = raw.get("finding") or raw.get("class") or ""
    impact = raw.get("impact") or ""
    versions = raw.get("versions") or ""
    credit = raw.get("credit") or ""
    tags = raw.get("tags") or ""
    image = raw.get("image") or ""

    return {
        "title": title,
        "description": description,
        "banner": banner,
        "tag": tag,
        "subtitle": subtitle,
        "platform": platform,
        "researcher": researcher,
        "published": published,
        "year": year,
        "slug": slug,
        "severity": severity,
        "target": target,
        "kind": kind,
        "finding": finding,
        "impact": impact,
        "versions": versions,
        "credit": credit,
        "tags": tags,
        "image": image,
    }


def kind_label(kind: str) -> str:
    if kind == "advisory":
        return "Advisory"
    if kind == "original":
        return "Original"
    return ""


def resolve_og_image(meta: dict[str, str]) -> str:
    raw = (meta.get("image") or "").strip()
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    if raw.startswith("/"):
        return f"https://thevillagehacker.com{raw}"
    if raw:
        return f"https://thevillagehacker.com/{raw.lstrip('/')}"
    slug = meta.get("slug") or "post"
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        local = ROOT / "assets" / "images" / "blogs" / f"{slug}{ext}"
        if local.is_file():
            return f"https://thevillagehacker.com/assets/images/blogs/{slug}{ext}"
    return "https://thevillagehacker.com/assets/images/img.png"


def build_facts_html(meta: dict[str, str]) -> str:
    rows: list[tuple[str, str]] = []
    label = kind_label(meta.get("kind") or "")
    if label:
        rows.append(("Kind", f"{label} research" if label == "Original" else "Advisory breakdown"))
    if meta.get("finding"):
        rows.append(("Class", meta["finding"]))
    if meta.get("impact"):
        rows.append(("Impact", meta["impact"]))
    if meta.get("versions"):
        rows.append(("Versions", meta["versions"]))
    if meta.get("credit"):
        rows.append(("Credit", meta["credit"]))
    if not rows:
        return ""
    inner = "\n".join(
        f"        <div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in rows
    )
    return f'<dl class="post-facts">\n{inner}\n    </dl>'


def build_json_ld(meta: dict[str, str], canonical_url: str, og_image: str) -> str:
    payload = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": meta["title"],
        "description": meta["description"],
        "datePublished": meta["published"],
        "url": canonical_url,
        "mainEntityOfPage": canonical_url,
        "image": og_image,
        "author": {
            "@type": "Person",
            "name": meta["researcher"],
            "url": "https://thevillagehacker.com/",
        },
        "publisher": {
            "@type": "Person",
            "name": "Naveen Jagadeesan",
            "url": "https://thevillagehacker.com/",
        },
    }
    return json.dumps(payload, ensure_ascii=True).replace("</", "<\\/")


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def build_page(meta: dict[str, str], article_html: str) -> str:
    slug = meta.get("slug") or "post"
    canonical_url = f"https://thevillagehacker.com/posts/{slug}.html"
    og_image = resolve_og_image(meta)
    kind = kind_label(meta.get("kind") or "")
    kicker = " · ".join(part for part in (kind.upper(), meta["tag"]) if part)
    _css, sev_label = severity_tag_class(meta["severity"])
    return POST_TEMPLATE.format(
        theme_boot=THEME_BOOT,
        title_html=esc(meta["title"]),
        description_html=esc(meta["description"]),
        kicker_html=esc(kicker),
        subtitle_html=esc(meta["subtitle"]),
        researcher_html=esc(meta["researcher"]),
        published_html=esc(meta["published"]),
        platform_html=esc(meta["platform"]),
        severity_label_html=esc(sev_label),
        facts_html=build_facts_html(meta),
        article_html=article_html,
        site_suffix=SITE_SUFFIX,
        canonical_url=esc(canonical_url),
        og_image=esc(og_image),
        og_image_alt=esc(meta["title"]),
        json_ld=build_json_ld(meta, canonical_url, og_image),
    )


def post_href(out_name: str) -> str:
    """Canonical archive href for a post filename."""
    name = out_name.replace("\\", "/").lstrip("/")
    if name.startswith("posts/"):
        return f"/{name}"
    return f"/posts/{name}"


def build_blog_tags(meta: dict[str, str]) -> str:
    tags = " ".join(
        filter(
            None,
            [
                meta["title"].lower(),
                meta["tag"].lower(),
                meta["target"].lower(),
                meta.get("platform", "").lower(),
                meta.get("description", "").lower(),
                meta["severity"].lower(),
                meta["year"],
            ],
        )
    )
    tags = re.sub(r"[^a-z0-9.\-/\s]+", " ", tags)
    return re.sub(r"\s+", " ", tags).strip()


# ---------------------------------------------------------------------------
# blog.html registration — threat case board cards
# ---------------------------------------------------------------------------

RE_DATA_ID = re.compile(r'data-id="(\d+)"')
RE_VENDOR_GROUP = re.compile(
    r'<div class="vendor-group[^"]*"\s+data-year="(\d{4})">',
    re.IGNORECASE,
)
RE_RESEARCH_ITEM = re.compile(
    r'<a\s+href="([^"]+)"\s+class="research-item[^"]*"[\s\S]*?</a>\s*',
    re.IGNORECASE,
)


def format_case_id(data_id: str | int) -> str:
    try:
        return f"CASE-{int(data_id):03d}"
    except (TypeError, ValueError):
        return f"CASE-{data_id}"


def tile_blurb(meta: dict[str, str], max_len: int = 150) -> str:
    """Short dossier blurb for blog case tiles (from description / subtitle)."""
    raw = (
        (meta.get("description") or "").strip()
        or (meta.get("subtitle") or "").strip()
        or (meta.get("target") or "").strip()
    )
    raw = re.sub(r"\s+", " ", raw)
    if len(raw) <= max_len:
        return raw
    cut = raw[: max_len - 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    # Avoid dangling conjunctions / cut mid-clause
    cut = re.sub(
        r"(\b(and|or|the|a|an|to|of|for|with|via|in|on)\s*)$",
        "",
        cut,
        flags=re.IGNORECASE,
    ).rstrip(" .,;:-—")
    return cut + "…"


def research_item_html(
    meta: dict[str, str],
    out_name: str,
    data_id: str = "",
) -> str:
    """Reading-list card for blog.html. data_id is unused; kept for callers."""
    del data_id
    css, label = severity_tag_class(meta["severity"])
    href = post_href(out_name)
    blurb = tile_blurb(meta, max_len=220)
    published = meta.get("published") or meta.get("year") or ""
    kind = (meta.get("kind") or "").strip().lower()
    kind_span = ""
    if kind == "advisory":
        kind_span = '<span class="post-card-tag tag-advisory">ADVISORY</span>'
    elif kind == "original":
        kind_span = '<span class="post-card-tag tag-original">ORIGINAL</span>'
    topics = [t.strip() for t in (meta.get("tags") or "").split(",") if t.strip()]
    topic_html = "".join(
        f'<span class="post-card-topic">{esc(t)}</span>' for t in topics[:4]
    )
    return f"""\
                <a class="post-card" href="{esc(href)}" data-published="{esc(published)}" data-severity="{esc(meta['severity'].lower())}" data-kind="{esc(kind)}">
                    <div class="post-card-kicker">
                        <time datetime="{esc(published)}">{esc(published)}</time>
                        {kind_span}
                        <span class="post-card-tag {css}">{label}</span>
                        {topic_html}
                    </div>
                    <h2>{esc(meta['title'])}</h2>
                    <p>{esc(blurb)}</p>
                    <span class="post-card-more">Read</span>
                </a>
"""


RE_POST_CARD = re.compile(
    r'<a class="post-card"[\s\S]*?</a>\s*',
    re.IGNORECASE,
)


def sync_archive_match_count(blog_html: str) -> str:
    """Keep the static #post-count label in sync with card count."""
    n = len(RE_POST_CARD.findall(blog_html))
    label = f"{n} post" if n == 1 else f"{n} posts"
    updated, count = re.subn(
        r'(id="post-count">)[^<]*',
        rf"\g<1>{label}",
        blog_html,
        count=1,
        flags=re.IGNORECASE,
    )
    return updated if count else blog_html


def blog_snippet(meta: dict[str, str], out_name: str, data_id: str = "NEWID") -> str:
    item = research_item_html(meta, out_name, data_id).rstrip() + "\n"
    return (
        f"<!-- paste into blog.html inside the {meta['year']} intel-year group "
        f"(or run converter without --no-blog) -->\n{item}"
    )


def next_blog_data_id(blog_html: str) -> int:
    ids = [int(x) for x in RE_DATA_ID.findall(blog_html)]
    return (max(ids) if ids else 0) + 1


def find_existing_item_id(blog_html: str, href: str) -> str | None:
    """Return data-id for an existing card with this href, if any."""
    for m in RE_RESEARCH_ITEM.finditer(blog_html):
        if m.group(1) == href:
            id_m = re.search(r'data-id="([^"]+)"', m.group(0))
            return id_m.group(1) if id_m else None
    return None


def _find_matching_close_div(html: str, open_pos: int) -> int:
    """
    Given index of a '<div ...>', return index just after its matching '</div>'.
    """
    # Find the end of the opening tag
    tag_end = html.find(">", open_pos)
    if tag_end < 0:
        raise ValueError("malformed div open tag")
    i = tag_end + 1
    depth = 1
    while i < len(html) and depth > 0:
        next_open = html.find("<div", i)
        next_close = html.find("</div>", i)
        if next_close < 0:
            raise ValueError("unclosed div while parsing blog.html vendor-group")
        if next_open != -1 and next_open < next_close:
            depth += 1
            i = next_open + 4
        else:
            depth -= 1
            i = next_close + len("</div>")
    return i


def _vendor_group_span(html: str, year: str) -> tuple[int, int] | None:
    for m in RE_VENDOR_GROUP.finditer(html):
        if m.group(1) == year:
            end = _find_matching_close_div(html, m.start())
            return m.start(), end
    return None


def _insert_item_into_group(group_html: str, item_html: str) -> str:
    """
    Insert case-file as the first card in the year group (newest-first).

    Prefers the .intel-cases grid inside the threat board layout.
    """
    cases = re.search(r'(<div class="intel-cases">\s*)', group_html, re.IGNORECASE)
    if cases:
        return (
            group_html[: cases.end()]
            + "\n"
            + item_html
            + group_html[cases.end() :]
        )

    label_re = re.compile(
        r'(<div class="vendor-label[^"]*">[^<]*</div>)(\r?\n)?',
        re.IGNORECASE,
    )
    m = label_re.search(group_html)
    if not m:
        open_end = group_html.find(">") + 1
        return group_html[:open_end] + "\n" + item_html + group_html[open_end:]
    return group_html[: m.end()] + "\n" + item_html + group_html[m.end() :]


def _year_group_block(year: str, item_html: str) -> str:
    return (
        f"""\
            <!-- {year} -->
            <div class="vendor-group intel-year" data-year="{year}">
                <div class="intel-year-rail">
                    <div class="vendor-label intel-year-badge">{year}</div>
                    <div class="intel-year-spine" aria-hidden="true"></div>
                </div>
                <div class="intel-cases">

{item_html.rstrip()}

                </div>
            </div>
"""
    )


def _archive_insert_fallback(html: str, group_block: str) -> str:
    """
    Insert a year group when no vendor-group exists yet.

    Supports the live blog.html (Research archive section) and older
    markers (id=archive-list / empty-state).
    """
    # Preferred: after the archive section label block
    label = re.search(
        r'(class="section-label archive-section-label"[\s\S]*?</div>\s*)',
        html,
        re.IGNORECASE,
    )
    if label:
        pos = label.end()
        return html[:pos] + "\n" + group_block + html[pos:]

    # id="archive-list" container (optional stable anchor)
    m = re.search(r'id="archive-list"[^>]*>', html, re.IGNORECASE)
    if m:
        # insert after opening tag of that element
        open_end = html.find(">", m.start()) + 1
        return html[:open_end] + "\n" + group_block + html[open_end:]

    # Legacy empty-state
    anchor = re.search(
        r'(id="empty-state"[^>]*>.*?</span>\s*</div>\s*)',
        html,
        re.DOTALL | re.IGNORECASE,
    )
    if anchor:
        pos = anchor.end()
        return html[:pos] + "\n" + group_block + html[pos:]

    # Research archive section — before its closing </section>
    sec = re.search(
        r'<section[^>]*aria-label="Research archive"[^>]*>',
        html,
        re.IGNORECASE,
    )
    if sec:
        close = html.find("</section>", sec.start())
        if close >= 0:
            return html[:close] + group_block + "\n        " + html[close:]

    # Absolute last resort: first </section> after archive-container
    cont = html.find("archive-container")
    close = html.find("</section>", cont if cont >= 0 else 0)
    if close >= 0:
        return html[:close] + group_block + "\n        " + html[close:]

    raise ValueError(
        "could not find Research archive insertion point in blog.html "
        "(expected vendor-group, archive-section-label, or archive-list)"
    )


def _insert_new_year_group(html: str, year: str, group_block: str) -> str:
    """
    Insert a new vendor-group among existing ones (years descending).
    """
    year_i = int(year)
    starts = list(RE_VENDOR_GROUP.finditer(html))
    if not starts:
        return _archive_insert_fallback(html, group_block)

    # Insert before first group with smaller year; else after last group
    insert_before: int | None = None
    last_end = 0
    for m in starts:
        y = int(m.group(1))
        end = _find_matching_close_div(html, m.start())
        last_end = end
        if y < year_i and insert_before is None:
            insert_before = m.start()
            break

    if insert_before is not None:
        return html[:insert_before] + group_block + "\n" + html[insert_before:]
    return html[:last_end] + "\n" + group_block + html[last_end:]


# Structural markers that publish_to_blog must never destroy.
# Mobile layout lives only in assets/css/style.css (global), not blog.html.
_BLOG_SHELL_MARKERS = (
    'href="/assets/css/style.css"',
    'class="intel-hero"',
    'id="post-list"',
    "body class=",
)


def _assert_blog_shell_intact(html: str, context: str = "blog.html") -> None:
    """Fail fast if a publish step would corrupt the global mobile-capable shell."""
    missing = [m for m in _BLOG_SHELL_MARKERS if m not in html]
    if missing:
        raise ValueError(
            f"{context}: publish would corrupt page shell (missing {missing!r}). "
            "Mobile layout is global CSS only — refuse to write a broken blog.html."
        )
    if "<style" in html.lower() and "assets/css/style.css" not in html:
        # Allow only if stylesheet still linked; inline <style> is not our mobile system.
        pass


def publish_to_blog(
    meta: dict[str, str],
    out_name: str,
    blog_path: Path | None = None,
    *,
    dry_run: bool = False,
) -> dict[str, str]:
    """
    Insert or update a post card in blog.html, newest published date first.

    Only rewrites the #post-list cards, grouped by year.
    """
    blog_path = blog_path or BLOG_HTML
    if not blog_path.is_file():
        raise FileNotFoundError(f"blog.html not found: {blog_path}")

    original = blog_path.read_text(encoding="utf-8")
    _assert_blog_shell_intact(original, str(blog_path))

    href = post_href(out_name)
    item = research_item_html(meta, out_name).strip()
    kept: list[str] = []
    action = "inserted"
    for match in RE_POST_CARD.finditer(original):
        block = match.group(0).strip()
        href_m = re.search(r'href="([^"]+)"', block)
        if href_m and href_m.group(1) == href:
            action = "updated"
            continue
        kept.append(block)
    kept.append(item)

    def published_of(block: str) -> str:
        found = re.search(r'data-published="([^"]+)"', block)
        return found.group(1) if found else ""

    kept.sort(key=published_of, reverse=True)
    by_year: dict[str, list[str]] = {}
    for block in kept:
        year = (published_of(block)[:4] or "undated")
        by_year.setdefault(year, []).append(block)
    sections = []
    for year, blocks in by_year.items():
        cards = "\n\n".join(blocks)
        sections.append(
            f'<section class="year-group" id="y{esc(year)}">\n'
            f'                <h2 class="year-heading">{esc(year)}</h2>\n'
            f"{cards}\n"
            f"            </section>"
        )
    inner = "\n\n            ".join(sections)
    start = "<!-- posts:start -->"
    end = "<!-- posts:end -->"
    if start not in original or end not in original:
        raise ValueError("blog.html is missing <!-- posts:start --> / <!-- posts:end -->")
    pre, rest = original.split(start, 1)
    _mid, post = rest.split(end, 1)
    html_out = pre + start + "\n" + inner + "\n            " + end + post

    html_out = sync_archive_match_count(html_out)
    _assert_blog_shell_intact(html_out, f"{blog_path} (after publish)")

    status = {
        "action": action,
        "href": href,
        "data_id": meta.get("published") or meta["year"],
        "year": meta["year"],
        "blog": str(blog_path),
        "cards": str(len(RE_POST_CARD.findall(html_out))),
    }

    if dry_run:
        status["action"] = f"dry-run:{action}"
        return status

    if html_out != original:
        blog_path.write_text(html_out, encoding="utf-8", newline="\n")
    if not dry_run:
        try:
            rebuild_feeds(html_out)
        except OSError as exc:
            print(f"warning: feeds not updated: {exc}", file=sys.stderr)
    return status


def _cards_from_blog(blog_html: str) -> list[dict[str, str]]:
    cards: list[dict[str, str]] = []
    for match in RE_POST_CARD.finditer(blog_html):
        block = match.group(0)
        href_m = re.search(r'href="([^"]+)"', block)
        title_m = re.search(r"<h2>(.*?)</h2>", block, re.DOTALL)
        desc_m = re.search(r"<p>(.*?)</p>", block, re.DOTALL)
        date_m = re.search(r'data-published="([^"]+)"', block)
        if not href_m or not title_m:
            continue
        href = href_m.group(1)
        loc = href if href.startswith("http") else f"https://thevillagehacker.com{href}"
        cards.append(
            {
                "href": loc,
                "title": html.unescape(re.sub(r"<[^>]+>", "", title_m.group(1))).strip(),
                "description": html.unescape(
                    re.sub(r"<[^>]+>", "", desc_m.group(1) if desc_m else "")
                ).strip(),
                "published": date_m.group(1) if date_m else "",
            }
        )
    return cards


def rebuild_feeds(blog_html: str | None = None) -> None:
    """Write rss.xml and sitemap.xml from the current blog archive."""
    if blog_html is None:
        blog_html = BLOG_HTML.read_text(encoding="utf-8")
    cards = _cards_from_blog(blog_html)
    today = date.today().isoformat()

    items = []
    for card in cards:
        pub = card["published"] or today
        items.append(
            "\n".join(
                [
                    "    <item>",
                    f"      <title>{esc(card['title'])}</title>",
                    f"      <link>{esc(card['href'])}</link>",
                    f"      <guid>{esc(card['href'])}</guid>",
                    f"      <pubDate>{esc(pub)}</pubDate>",
                    f"      <description>{esc(card['description'])}</description>",
                    "    </item>",
                ]
            )
        )
    rss = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<rss version="2.0">',
            "  <channel>",
            "    <title>thevillagehacker</title>",
            "    <link>https://thevillagehacker.com/</link>",
            "    <description>Vulnerability research notes from Naveen Jagadeesan.</description>",
            "    <language>en</language>",
            *items,
            "  </channel>",
            "</rss>",
            "",
        ]
    )
    (ROOT / "rss.xml").write_text(rss, encoding="utf-8", newline="\n")

    urls = [
        ("https://thevillagehacker.com/", today, "weekly"),
        ("https://thevillagehacker.com/about.html", today, "monthly"),
        ("https://thevillagehacker.com/blog.html", today, "weekly"),
        ("https://thevillagehacker.com/ctf.html", today, "monthly"),
    ]
    for card in cards:
        urls.append((card["href"], card["published"] or today, "yearly"))
    url_xml = []
    for loc, lastmod, freq in urls:
        url_xml.append(
            "  <url>\n"
            f"    <loc>{esc(loc)}</loc>\n"
            f"    <lastmod>{esc(lastmod)}</lastmod>\n"
            f"    <changefreq>{freq}</changefreq>\n"
            "  </url>"
        )
    sitemap = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *url_xml,
            "</urlset>",
            "",
        ]
    )
    (ROOT / "sitemap.xml").write_text(sitemap, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Convert Markdown + YAML front matter into a publish-ready blog post "
            "HTML page (black + red cyber template) and register it on blog.html."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python tools/md_to_post.py drafts/my-writeup.md\n"
            "  python tools/md_to_post.py drafts/my-writeup.md --no-blog\n"
            "  python tools/md_to_post.py drafts/my-writeup.md --dry-run\n"
        ),
    )
    parser.add_argument(
        "markdown",
        type=Path,
        help="Path to the Markdown source file",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output HTML path (default: posts/<slug>.html)",
    )
    parser.add_argument(
        "--body-only",
        action="store_true",
        help="Write only the converted <article> body HTML",
    )
    parser.add_argument(
        "--blog-snippet",
        action="store_true",
        help="Also print a blog.html research-item snippet to stdout",
    )
    parser.add_argument(
        "-b",
        "--publish-blog",
        dest="publish_blog",
        action="store_true",
        default=True,
        help="Register or update this post in blog.html (default: on)",
    )
    parser.add_argument(
        "--no-blog",
        dest="publish_blog",
        action="store_false",
        help="Do not modify blog.html",
    )
    parser.add_argument(
        "--blog-file",
        type=Path,
        default=None,
        help=f"Path to blog archive HTML (default: {BLOG_HTML.name})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and report metadata without writing files",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Print full HTML to stdout instead of writing a file",
    )
    args = parser.parse_args(argv)

    md_path = args.markdown
    if not md_path.is_file():
        print(f"error: file not found: {md_path}", file=sys.stderr)
        return 1

    raw_meta, body = parse_markdown_file(md_path)
    meta = resolve_meta(raw_meta, md_path)
    article_html = md_to_html(body)

    if args.body_only:
        page = article_html
    else:
        page = build_page(meta, article_html)

    out_path = args.output
    if out_path is None:
        out_path = POSTS_DIR / f"{meta['slug']}.html"

    print("── metadata ──────────────────────────")
    for k in (
        "title",
        "slug",
        "published",
        "tag",
        "platform",
        "severity",
        "researcher",
    ):
        print(f"  {k:12} {meta[k]}")
    print(f"  output       {out_path}")
    print("─────────────────────────────────────")

    if args.dry_run:
        print("dry-run: no files written")
        if args.blog_snippet or args.publish_blog:
            blog_path = args.blog_file or BLOG_HTML
            preview_id = "NEWID"
            if blog_path.is_file():
                try:
                    text = blog_path.read_text(encoding="utf-8")
                    existing = find_existing_item_id(text, post_href(out_path.name))
                    preview_id = existing or str(next_blog_data_id(text))
                except OSError:
                    pass
            print("\n── blog.html snippet ─────────────────")
            print(blog_snippet(meta, out_path.name, preview_id))
        if args.publish_blog:
            try:
                status = publish_to_blog(
                    meta,
                    out_path.name,
                    args.blog_file or BLOG_HTML,
                    dry_run=True,
                )
                print(
                    f"blog: would {status['action']} "
                    f"id={status['data_id']} href={status['href']} "
                    f"year={status['year']} cards={status.get('cards', '?')}"
                )
            except (OSError, ValueError) as exc:
                print(f"blog: dry-run failed: {exc}", file=sys.stderr)
                return 1
        else:
            print("blog: skipped (--no-blog)")
        return 0

    if args.stdout:
        sys.stdout.write(page)
        if not page.endswith("\n"):
            sys.stdout.write("\n")
    else:
        out_path = out_path.resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(page, encoding="utf-8", newline="\n")
        rel = (
            out_path.relative_to(ROOT)
            if out_path.is_relative_to(ROOT)
            else out_path
        )
        print(f"wrote {rel}")

    # Default: register hyperlink card on blog.html
    if args.publish_blog:
        if args.body_only:
            print(
                "warning: blog registration skipped with --body-only "
                "(use full page conversion to publish)",
                file=sys.stderr,
            )
        else:
            try:
                status = publish_to_blog(
                    meta,
                    out_path.name,
                    args.blog_file or BLOG_HTML,
                    dry_run=False,
                )
                blog_rel = Path(status["blog"])
                try:
                    blog_rel = blog_rel.resolve().relative_to(ROOT)
                except ValueError:
                    pass
                print(
                    f"blog: {status['action']} id={status['data_id']} "
                    f"href={status['href']} year={status['year']} "
                    f"cards={status.get('cards', '?')} → {blog_rel}"
                )
            except (OSError, ValueError) as exc:
                print(f"error: failed to update blog.html: {exc}", file=sys.stderr)
                return 1
    else:
        print("blog: skipped (--no-blog)")

    if args.blog_snippet:
        blog_path = args.blog_file or BLOG_HTML
        snippet_id = "NEWID"
        if blog_path.is_file():
            text = blog_path.read_text(encoding="utf-8")
            snippet_id = (
                find_existing_item_id(text, post_href(out_path.name))
                or str(next_blog_data_id(text))
            )
        print("\n── blog.html snippet ─────────────────")
        print(blog_snippet(meta, out_path.name, snippet_id))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
