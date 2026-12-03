"""Generates the cover picture with OpenAI's image API. If no key is set or the call fails,
returns None and the carousel falls back to a text-only cover - the post still goes out."""
import base64
import os

import requests

MODEL = os.environ.get("OPENAI_IMAGE_MODEL") or "gpt-image-1"
SAFETY = (" Documentary photographic style, natural light, rich but muted colours. "
          "No identifiable faces, no real people, no logos, no brand names, no text, no signage, no watermarks.")


def cover_image(prompt: str | None) -> str | None:
    """Returns a data: URI (base64 PNG/JPEG) or None."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key or not prompt:
        print("[images] no OPENAI_API_KEY or prompt - using text-only cover")
        return None
    try:
        r = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": MODEL, "prompt": prompt.strip() + SAFETY, "size": "1024x1536", "n": 1},
            timeout=180,
        )
        r.raise_for_status()
        item = r.json()["data"][0]
        if item.get("b64_json"):
            return "data:image/png;base64," + item["b64_json"]
        if item.get("url"):  # some models return a URL instead
            img = requests.get(item["url"], timeout=60).content
            return "data:image/png;base64," + base64.b64encode(img).decode()
    except Exception as e:  # never let a picture problem stop the post
        print(f"[images] cover generation failed: {e}")
    return None
