"""유튜브에 영상을 올린다. 기본은 비공개(private)라서, 네모님이 스튜디오에서 확인하고 공개로 바꾼다.

필요한 환경 변수(GitHub Secrets):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN  (scripts/get_youtube_token.py 로 한 번 발급)
  YT_PRIVACY  (선택, 기본 private. unlisted 도 가능)
"""
from __future__ import annotations

import os
from pathlib import Path

from .schema import Short

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def description(short: Short) -> str:
    lines = [short.caption]
    if short.cta:
        lines.append(short.cta)
    if short.note:
        lines.append(f"※ {short.note}")
    lines.append("")
    for s in short.slides:
        if s.kind == "item" and s.source_url:
            lines.append(f"• {s.title}")
            lines.append(f"  {s.source_name}: {s.source_url}")
    lines += ["", "원문 기사를 읽고 직접 요약했어요. 음성은 AI 음성 합성으로 만들었어요.", "#Shorts #개발자뉴스"]
    return "\n".join(lines)


def title(short: Short) -> str:
    t = short.title.strip()
    if short.edition == "security" and not t.startswith("[보안 편]"):
        t = f"[보안 편] {t}"
    return t if "#shorts" in t.lower() else f"{t} #Shorts"[:100]


def upload(short: Short, video: Path) -> str:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {
            "title": title(short),
            "description": description(short),
            "tags": short.tags,
            "categoryId": "28",           # 과학기술
            "defaultLanguage": "ko",
            "defaultAudioLanguage": "ko",
        },
        "status": {
            "privacyStatus": os.environ.get("YT_PRIVACY", "private"),
            "selfDeclaredMadeForKids": False,
        },
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]
