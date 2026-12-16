"""One-shot: rebuild ctf.html as a year-grouped machine log."""
from __future__ import annotations

import html
import re
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME_BOOT = (
    '<script>(function(){try{var t=localStorage.getItem("tvh_theme");'
    'if(t!=="light"&&t!=="dark")t="light";'
    'document.documentElement.setAttribute("data-theme",t);'
    'var m=document.querySelector(\'meta[name="theme-color"]\');'
    'if(m)m.setAttribute("content",t==="light"?"#ffffff":"#121318");'
    '}catch(e){document.documentElement.setAttribute("data-theme","light");}'
    "})();</script>"
)

HEAD = f"""\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
    <title>CTF Writeups — thevillagehacker</title>
    <meta name="description" content="Proving Grounds Play and Practice walkthroughs. Full notes on GitBook.">

    <link rel="canonical" href="https://thevillagehacker.com/ctf.html">
    <meta property="og:type" content="website">
    <meta property="og:site_name" content="thevillagehacker">
    <meta property="og:url" content="https://thevillagehacker.com/ctf.html">
    <meta property="og:title" content="CTF Writeups — thevillagehacker">
    <meta property="og:description" content="Proving Grounds Play and Practice walkthroughs. Full notes on GitBook.">
    <meta property="og:image" content="https://thevillagehacker.com/assets/images/img.png">
    <meta property="og:image:width" content="1673">
    <meta property="og:image:height" content="940">
    <meta property="og:image:alt" content="thevillagehacker — Security Researcher">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:site" content="@thevillagehackr">
    <meta name="twitter:title" content="CTF Writeups — thevillagehacker">
    <meta name="twitter:description" content="Proving Grounds Play and Practice walkthroughs. Full notes on GitBook.">
    <meta name="twitter:image" content="https://thevillagehacker.com/assets/images/img.png">

    <link rel="icon" href="/assets/images/favicon.svg" type="image/svg+xml">
    <link rel="icon" href="/assets/images/favicon-32.png" type="image/png" sizes="32x32">
    <link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png" sizes="180x180">
    <meta name="theme-color" content="#ffffff">
    {THEME_BOOT}
    <link rel="alternate" type="application/rss+xml" title="thevillagehacker research" href="https://thevillagehacker.com/rss.xml">

    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Poppins:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="/assets/css/style.css">
</head>
"""


def parse_items() -> list[dict[str, str]]:
    raw = subprocess.check_output(["git", "show", "HEAD:ctf.html"], encoding="utf-8")
    pattern = re.compile(
        r'<a class="post-card" href="([^"]+)"[\s\S]*?'
        r'<time datetime="([^"]+)">[\s\S]*?'
        r'<span class="post-card-tag">([^<]+)</span>[\s\S]*?'
        r"<h2>([^<]+)</h2>",
        re.IGNORECASE,
    )
    items = []
    for m in pattern.finditer(raw):
        items.append(
            {
                "href": m.group(1),
                "date": m.group(2),
                "track": m.group(3).strip().upper(),
                "name": m.group(4).strip(),
            }
        )
    return items


def row_html(item: dict[str, str]) -> str:
    name = html.escape(item["name"])
    href = html.escape(item["href"], quote=True)
    date = html.escape(item["date"])
    track = html.escape(item["track"])
    track_class = "play" if track == "PLAY" else "practice"
    mmdd = date[5:] if len(date) >= 10 else date
    return (
        f'            <a class="ctf-row" href="{href}" target="_blank" rel="noopener" '
        f'data-track="{track_class}" data-name="{html.escape(item["name"].lower())}">'
        f'<span class="ctf-row-date"><time datetime="{date}">{html.escape(mmdd)}</time></span>'
        f'<span class="ctf-row-name">{name}</span>'
        f'<span class="ctf-row-track ctf-track-{track_class}">{track}</span>'
        f'<span class="ctf-row-go" aria-hidden="true">↗</span></a>'
    )


def main() -> None:
    items = parse_items()
    if len(items) < 50:
        raise SystemExit(f"expected ~76 writeups, got {len(items)}")

    by_year: dict[str, list[dict[str, str]]] = defaultdict(list)
    for item in items:
        by_year[item["date"][:4]].append(item)

    play = sum(1 for i in items if i["track"] == "PLAY")
    practice = sum(1 for i in items if i["track"] == "PRACTICE")

    years_html = []
    for year in sorted(by_year, reverse=True):
        rows = "\n".join(row_html(i) for i in by_year[year])
        years_html.append(
            f'''        <section class="ctf-year" data-year="{year}">
            <h2 class="ctf-year-label">{year} <span>{len(by_year[year])}</span></h2>
            <div class="ctf-log">
{rows}
            </div>
        </section>'''
        )

    body = f"""\
<body class="landing-page blog-archive ctf-page">
    <a class="skip-link" href="#main">Skip to content</a>

    <nav class="top-nav landing-nav">
        <div class="nav-inner landing-nav-inner">
            <a href="/" class="nav-brand">
                <img class="nav-logo" src="/assets/images/favicon.svg" alt="thevillagehacker" width="32" height="32">
                <span class="status-dot" title="online"></span>
            </a>
            <div class="nav-right">
                <a href="/" class="nav-link">Home</a>
                <a href="/blog.html" class="nav-link">Blogs</a>
                <a href="/ctf.html" class="nav-link nav-link-active">CTF Writeups</a>
                <a href="/about.html" class="nav-link">About</a>
            </div>
        </div>
    </nav>

    <div class="container landing-container archive-container" id="main">
        <section class="intel-hero" aria-label="CTF writeups">
            <div class="intel-hero-main">
                <div class="intel-kicker">
                    <span class="pulse-ring"></span>
                    <span>CTF</span>
                </div>
                <h1 class="intel-title">CTF writeups</h1>
                <p class="intel-lead">
                    Proving Grounds Play and Practice. Each row opens the walkthrough on GitBook.
                </p>
                <p class="post-count-line" id="ctf-count">{len(items)} boxes · {play} play · {practice} practice</p>
            </div>
        </section>

        <div class="ctf-toolbar">
            <div class="ctf-filters" role="group" aria-label="Filter by track">
                <button type="button" class="ctf-chip is-on" data-filter="all">All</button>
                <button type="button" class="ctf-chip" data-filter="play">Play</button>
                <button type="button" class="ctf-chip" data-filter="practice">Practice</button>
            </div>
            <label class="ctf-search">
                <span class="visually-hidden">Filter boxes</span>
                <input type="search" id="ctf-q" placeholder="Filter by name" autocomplete="off">
            </label>
        </div>

{chr(10).join(years_html)}

        <p class="ctf-gitbook">
            Source:
            <a href="https://thevillagehacker-security.gitbook.io/ctf-writeups" target="_blank" rel="noopener">GitBook</a>
        </p>

        <footer class="landing-footer archive-footer">
            <span class="footer-left">© <span id="year"></span> thevillagehacker</span>
            <span class="footer-right"><a href="https://thevillagehacker-security.gitbook.io/ctf-writeups" target="_blank" rel="noopener">GitBook</a></span>
        </footer>
    </div>

    <script src="/assets/js/site.js" defer></script>
    <script src="/assets/js/ctf.js" defer></script>
</body>
</html>
"""
    (ROOT / "ctf.html").write_text(HEAD + "\n" + body, encoding="utf-8", newline="\n")
    print(f"wrote ctf.html ({len(items)} boxes, {len(by_year)} years)")


if __name__ == "__main__":
    main()
