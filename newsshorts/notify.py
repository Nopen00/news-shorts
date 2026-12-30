"""결과를 디스코드 웹훅으로 알린다(DISCORD_WEBHOOK_URL 이 없으면 아무것도 안 함). 표준 라이브러리만 쓴다."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request


def notify(text: str) -> bool:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        return False
    parts, cur = [], ""
    for line in text.splitlines():           # 디스코드는 한 번에 2000자까지라 줄 단위로 나눈다
        if cur and len(cur) + len(line) + 1 > 1900:
            parts.append(cur)
            cur = ""
        cur += line[:1900] + "\n"
    parts.append(cur)
    ok = True
    for p in parts:
        req = urllib.request.Request(url, data=json.dumps({"content": p}).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "news-shorts (github actions)"})
        try:
            urllib.request.urlopen(req, timeout=15).close()
        except (urllib.error.URLError, OSError) as e:
            print(f"디스코드 알림 실패: {e}")   # 주소는 찍지 않는다
            ok = False
        time.sleep(0.7)
    print(f"디스코드 알림 {'보냄' if ok else '일부 실패'}: {text.splitlines()[0][:40] if text else ''}")
    return ok
