"""Daily run: write -> fact-check -> render -> host images -> publish -> log."""
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))

from content import generate_post  # noqa: E402
from render import render  # noqa: E402

HISTORY = ROOT / "data" / "history.json"


def load_history() -> list[dict]:
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


def public_urls(paths: list[Path]) -> list[str]:
    """Images are committed to this repo and served via raw.githubusercontent.com.
    The repo must be public for Instagram to fetch them."""
    repo = os.environ["GITHUB_REPOSITORY"]          # e.g. mathen/ig-trivia-agent
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    rels = [str(p.relative_to(ROOT)) for p in paths]
    subprocess.run(["git", "add", *rels], cwd=ROOT, check=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", f"slides {paths[0].parent.name}"], cwd=ROOT, check=True)
    subprocess.run(["git", "push"], cwd=ROOT, check=True)
    return [f"https://raw.githubusercontent.com/{repo}/{branch}/{r}" for r in rels]


def main() -> None:
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    today = dt.date.today().isoformat()
    history = load_history()

    out_dir = ROOT / "posts" / today
    draft = out_dir / "post.json"
    if not dry_run and draft.exists() and any(h["date"] == today and h.get("dry_run") for h in history):
        # Publish the post already previewed in today's dry run instead of writing a new one.
        post = json.loads(draft.read_text())
        history = [h for h in history if not (h["date"] == today and h.get("dry_run"))]
        print(f"[main] reusing today's previewed post '{post['topic_id']}'")
    else:
        post = generate_post([h["topic_id"] for h in history])
    out_dir.mkdir(parents=True, exist_ok=True)
    draft.write_text(json.dumps(post, indent=2, ensure_ascii=False))
    slides = render(post, out_dir)
    print(f"[main] rendered {len(slides)} slides for '{post['topic_id']}'")

    caption = post["caption"].strip() + "\n\n" + " ".join("#" + t.lstrip("#") for t in post["hashtags"])
    media_id = None
    if dry_run:
        print("[main] DRY_RUN=true - skipping publish")
    else:
        from instagram import publish_carousel
        urls = public_urls(slides)
        media_id = publish_carousel(urls, caption)
        print(f"[main] published media {media_id}")

    history.append({"date": today, "topic_id": post["topic_id"], "hook": post["hook"],
                    "media_id": media_id, "dry_run": dry_run})
    HISTORY.parent.mkdir(exist_ok=True)
    HISTORY.write_text(json.dumps(history, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
