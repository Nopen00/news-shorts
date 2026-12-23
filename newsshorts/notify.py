"""결과를 디스코드 웹훅으로 알린다(DISCORD_WEBHOOK_URL 이 없으면 아무것도 안 함)."""
from __future__ import annotations

import os

import requests


def notify(text: str) -> None:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        return
    try:
        requests.post(url, json={"content": text[:1900]}, timeout=15)
    except requests.RequestException:
        pass
