"""Renders carousel slides (1080x1350 PNG) from the post JSON using HTML + Playwright."""
import html
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

HANDLE = os.environ.get("IG_HANDLE", "@yourhandle")
W, H = 1080, 1350

BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,800&family=Inter:wght@400;500;700&display=swap');
* { margin:0; padding:0; box-sizing:border-box; }
body { width:1080px; height:1350px; font-family:'Inter',Arial,sans-serif; overflow:hidden; }
.slide { width:1080px; height:1350px; padding:96px 88px 160px; position:relative; display:flex; flex-direction:column; justify-content:center; }
.dark  { background:#14161a; color:#f4efe6; }
.light { background:#f4efe6; color:#14161a; }
.accent { color:#e0a43a; }
.tag { font-size:26px; font-weight:700; letter-spacing:4px; text-transform:uppercase; color:#e0a43a; }
.h1 { font-family:'Fraunces',Georgia,serif; font-weight:800; font-size:96px; line-height:1.05; margin-top:48px; }
.sub { font-size:38px; line-height:1.4; margin-top:40px; opacity:.85; }
.num { font-family:'Fraunces',Georgia,serif; font-size:150px; font-weight:800; color:#e0a43a; line-height:1; }
.h2 { font-family:'Fraunces',Georgia,serif; font-weight:600; font-size:76px; line-height:1.1; margin-top:36px; }
.body { font-size:46px; line-height:1.5; margin-top:44px; }
.foot { position:absolute; left:88px; right:88px; bottom:72px; display:flex; justify-content:space-between;
        font-size:26px; opacity:.7; }
.bar { width:120px; height:8px; background:#e0a43a; margin-top:44px; }
.swipe { font-size:30px; font-weight:700; color:#e0a43a; }
.quote { font-family:'Fraunces',Georgia,serif; font-size:88px; line-height:1.2; font-weight:600; margin-top:60px; }
"""


def _page(inner: str, theme: str, idx: int, total: int, swipe: bool) -> str:
    right = '<span class="swipe">Swipe &rarr;</span>' if swipe else f"<span>{idx}/{total}</span>"
    return f"""<html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head>
<body><div class="slide {theme}">{inner}
<div class="foot"><span>{html.escape(HANDLE)}</span>{right}</div></div></body></html>"""


def build_slides(post: dict) -> list[str]:
    e = html.escape
    pages = []
    story = post["slides"]
    total = len(story) + 3

    pages.append(("dark", f"""<div class="tag">{e(post.get('category','BUSINESS HISTORY'))}</div>
<div class="h1">{e(post['hook'])}</div><div class="bar"></div>
<div class="sub">{e(post.get('subhook',''))}</div>""", True))

    for i, s in enumerate(story, start=1):
        theme = "light" if i % 2 else "dark"
        pages.append((theme, f"""<div class="num">{i:02d}</div>
<div class="h2">{e(s['heading'])}</div><div class="body">{e(s['body'])}</div>""", False))

    pages.append(("dark", f"""<div class="tag">The lesson</div>
<div class="quote">&ldquo;{e(post['lesson'])}&rdquo;</div>""", False))

    pages.append(("light", f"""<div class="tag">Daily business trivia</div>
<div class="h1">One story from business history, every day.</div><div class="bar"></div>
<div class="sub">Follow <b>{e(HANDLE)}</b> and save this for your next strategy discussion.</div>""", False))

    return [_page(inner, theme, n, total, swipe) for n, (theme, inner, swipe) in enumerate(pages, start=1)]


def render(post: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H})
        for n, doc in enumerate(build_slides(post), start=1):
            page.set_content(doc, wait_until="networkidle")
            path = out_dir / f"slide_{n:02d}.jpg"
            page.screenshot(path=str(path), type="jpeg", quality=92)  # Instagram requires JPEG
            paths.append(path)
        browser.close()
    return paths
