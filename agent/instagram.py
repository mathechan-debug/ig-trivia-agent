"""Publishes a carousel through the Instagram Graph API using a never-expiring
system-user token from Meta Business (portfolio: Daily Business Trivia)."""
import os
import time

import requests

GRAPH = os.environ.get("IG_GRAPH_BASE", "https://graph.facebook.com/v21.0")
DEFAULT_IG_USER_ID = "17841480396502688"  # @dailybiztrivia


def _token() -> str:
    return os.environ["IG_ACCESS_TOKEN"]


def _get(path: str, **params) -> dict:
    params["access_token"] = _token()
    r = requests.get(f"{GRAPH}/{path}", params=params, timeout=30)
    if not r.ok:
        raise RuntimeError(f"Instagram API error {r.status_code}: {r.text}")
    return r.json()


def _post(path: str, **params) -> dict:
    params["access_token"] = _token()
    r = requests.post(f"{GRAPH}/{path}", data=params, timeout=60)
    if not r.ok:
        raise RuntimeError(f"Instagram API error {r.status_code}: {r.text}")
    return r.json()


def ig_user_id() -> str:
    """Use IG_USER_ID if set, otherwise look it up from the token."""
    uid = os.environ.get("IG_USER_ID") or DEFAULT_IG_USER_ID
    info = _get(uid, fields="username")
    print(f"[instagram] publishing as @{info.get('username')}")
    return uid


def _wait_ready(container_id: str, timeout_s: int = 300) -> None:
    start = time.time()
    while time.time() - start < timeout_s:
        status = _get(container_id, fields="status_code").get("status_code")
        if status == "FINISHED":
            return
        if status == "ERROR":
            raise RuntimeError(f"Media container {container_id} failed to process")
        time.sleep(5)
    raise TimeoutError(f"Container {container_id} not ready in {timeout_s}s")


def publish_carousel(image_urls: list[str], caption: str) -> str:
    """image_urls must be public HTTPS URLs to JPEGs. Returns the published media id."""
    user = ig_user_id()
    children = []
    for url in image_urls[:10]:  # Instagram allows up to 10 items per carousel
        children.append(_post(f"{user}/media", image_url=url, is_carousel_item="true")["id"])
    for cid in children:
        _wait_ready(cid)

    parent = _post(f"{user}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)
    _wait_ready(parent["id"])
    return _post(f"{user}/media_publish", creation_id=parent["id"])["id"]
