"""Renders carousel slides (1080x1350 JPEG) from the post JSON using HTML + Playwright.
Slides: photo cover -> story -> stat -> timeline -> lesson -> follow (max 10, Instagram's limit)."""
import html
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from images import cover_image

HANDLE = os.environ.get("IG_HANDLE", "@yourhandle")
W, H = 1080, 1350
GOLD, INK, CREAM = "#e0a43a", "#14161a", "#f4efe6"

BASE_CSS = (Path(__file__).parent / "style.css").read_text()

CHART_ICON = f"""<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="{GOLD}" stroke-width="1.8">
<path d="M3 20h18M6 16v-4M11 16V8M16 16v-6M20 5l-5 5-3-3-5 5"/></svg>"""


def _page(inner: str, theme: str, idx: int, total: int, swipe: bool, style: str = "") -> str:
    right = '<span class="swipe">Swipe &rarr;</span>' if swipe else f"<span>{idx}/{total}</span>"
    return f"""<html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head>
<body><div class="slide {theme}" style="{style}">{inner}
<div class="foot"><span>{html.escape(HANDLE)}</span>{right}</div></div></body></html>"""


def build_slides(post: dict, cover_uri: str | None = None) -> list[str]:
    e = html.escape
    pages = []  # (theme, inner, swipe, style)

    cover_inner = f"""<div class="tag">{e(post.get('category', 'BUSINESS HISTORY'))}</div>
<div class="h1">{e(post['hook'])}</div><div class="bar"></div>
<div class="sub">{e(post.get('subhook', ''))}</div>"""
    if cover_uri:
        pages.append(("photo", cover_inner, True, f"background-image:url('{cover_uri}')"))
    else:
        pages.append(("dark", cover_inner, True, ""))

    story = post["slides"][:5]
    for i, s in enumerate(story, start=1):
        theme = "light" if i % 2 else "dark"
        pages.append((theme, f"""<div class="num">{i:02d}</div>
<div class="h2">{e(s['heading'])}</div><div class="body">{e(s['body'])}</div>""", False, ""))

    stat = post.get("stat") or {}
    if stat.get("value"):
        # place the stat after the second story slide so it breaks up the text
        pages.insert(min(3, len(pages)), ("dark", f"""<div class="ring"></div>{CHART_ICON}
<div class="tag" style="margin-top:36px">By the numbers</div>
<div class="statv">{e(stat['value'])}</div><div class="statl">{e(stat.get('label', ''))}</div>""", False, ""))

    timeline = post.get("timeline") or []
    if timeline:
        evs = "".join(f"""<div class="ev"><div class="yr">{e(str(t.get('year', '')))}</div>
<div class="evt">{e(t.get('event', ''))}</div></div>""" for t in timeline[:5])
        pages.append(("light", f"""<div class="tag">The timeline</div><div class="tl">{evs}</div>""", False, ""))

    pages.append(("dark", f"""<div class="tag">The lesson</div>
<div class="quote">&ldquo;{e(post['lesson'])}&rdquo;</div>""", False, ""))

    pages.append(("light", f"""<div class="tag">Daily business trivia</div>
<div class="h1">One story from business history, every day.</div><div class="bar"></div>
<div class="sub">Follow <b>{e(HANDLE)}</b> and save this for your next strategy discussion.</div>""", False, ""))

    pages = pages[:10]  # Instagram carousel limit
    total = len(pages)
    return [_page(inner, theme, n, total, swipe, style)
            for n, (theme, inner, swipe, style) in enumerate(pages, start=1)]


def render(post: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cover = cover_image(post.get("image_prompt"))
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H})
        for n, doc in enumerate(build_slides(post, cover), start=1):
            page.set_content(doc, wait_until="networkidle")
            path = out_dir / f"slide_{n:02d}.jpg"
            page.screenshot(path=str(path), type="jpeg", quality=92)  # Instagram requires JPEG
            paths.append(path)
        browser.close()
    return paths
