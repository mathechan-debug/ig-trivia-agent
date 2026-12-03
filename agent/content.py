"""Generates a business-history carousel with Claude, then fact-checks it."""
import json
import os
import re

import anthropic

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5")

WRITER_PROMPT = """You write a daily Instagram carousel about BUSINESS & LEADERSHIP HISTORY.
Each post tells one true, well-documented story: a decision, a bet, a blunder or a turnaround
from business history (any era, any country - include Indian companies often).
Alternate between "what worked" and "what didn't work" stories.

Topics already covered (do NOT repeat these companies/stories):
{history}

Return ONLY valid JSON, no markdown, in this exact shape:
{{
  "topic_id": "short-kebab-case-id-of-the-story",
  "category": "WHAT WORKED" or "WHAT FAILED" or "LEADERSHIP",
  "hook": "Cover headline, max 9 words, curiosity-driven",
  "subhook": "One line under the headline, max 14 words",
  "slides": [
    {{"heading": "max 6 words", "body": "max 40 words, plain and vivid"}}
  ],
  "stat": {{"value": "one striking number or comparison, max 12 characters, e.g. '₹3 vs ₹13' or '40%'", "label": "what the number means, max 14 words"}},
  "timeline": [
    {{"year": "1969", "event": "max 8 words"}}
  ],
  "image_prompt": "A photographic scene for the cover that evokes the story's era and setting: place, objects, light, mood. NO real or identifiable people's faces, NO company logos, NO brand names or packaging, NO text or signage. Max 60 words.",
  "lesson": "The one-line takeaway, max 18 words",
  "caption": "Instagram caption, 60-120 words, ends with a question to drive comments",
  "hashtags": ["10 to 15 relevant hashtags without the # sign"],
  "sources": ["1-3 well-known public sources a reader could check"]
}}
Rules:
- 4 or 5 items in "slides" (the story in sequence: context, the decision, what happened, why).
- "stat" must be a well-documented figure from the story; if none is solid, use a year or a simple fact.
- 3 to 5 items in "timeline", in chronological order, every year well documented.
- Only use facts that are widely documented. Use years and numbers only if you are confident.
- No emojis in slide text. Indian English spelling.
"""

CHECK_PROMPT = """You are a strict fact-checker. Review this Instagram carousel about business history.
For every factual claim (names, years, numbers, outcomes) - including the "stat" and every "timeline" entry -
decide if it is accurate and well documented. Also make sure "image_prompt" contains no real people, logos, brands or text.

Carousel JSON:
{post}

Return ONLY valid JSON:
{{
  "verdict": "PASS" or "FIX" or "REJECT",
  "issues": ["short description of each problem"],
  "corrected_post": <the full carousel JSON with any errors corrected, or null if REJECT>
}}
Use REJECT if the core story is false, disputed or a myth. Use FIX if only details need correcting.
"""


def _client():
    return anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def _ask_json(prompt: str) -> dict:
    msg = _client().messages.create(
        model=MODEL,
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in msg.content if b.type == "text")
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"No JSON in model reply: {text[:300]}")
    return json.loads(match.group(0))


def generate_post(history: list[str], max_attempts: int = 3) -> dict:
    """Write a post and fact-check it; retry with a new story if rejected."""
    recent = history[-200:]
    for attempt in range(1, max_attempts + 1):
        post = _ask_json(WRITER_PROMPT.format(history="\n".join(recent) or "(none yet)"))
        check = _ask_json(CHECK_PROMPT.format(post=json.dumps(post, ensure_ascii=False)))
        verdict = check.get("verdict", "REJECT")
        print(f"[content] attempt {attempt}: {post.get('topic_id')} -> {verdict} {check.get('issues')}")
        if verdict == "PASS":
            return post
        if verdict == "FIX" and check.get("corrected_post"):
            return check["corrected_post"]
        recent.append(post.get("topic_id", ""))  # don't retry the same story
    raise RuntimeError("Could not produce a fact-checked post after retries")
