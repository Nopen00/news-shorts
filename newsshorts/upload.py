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


FIRST = "2026-12-28"     # 채널에 처음 올라간 영상(EP.1). 그 전 원고는 샘플이라 세지 않는다


def video_number(script: Path) -> int | None:
    """몇 번째 영상인지. 원고 파일 순서로 세니 같은 원고를 다시 올려도 번호가 그대로다(본편 다음이 보안 편)."""
    keys = sorted(p.stem for p in script.parent.glob("????-??-??*.json") if p.stem >= FIRST)
    return keys.index(script.stem) + 1 if script.stem in keys else None


def title(short: Short, script: Path) -> str:
    """예: 12월 29일 개발자 뉴스 EP.2 / 12월 29일 개발자 보안 뉴스 EP.3"""
    _, m, d = map(int, short.date.split("-"))
    n = video_number(script)
    return f"{m}월 {d}일 개발자 {'보안 ' if short.edition == 'security' else ''}뉴스" + (f" EP.{n}" if n else "")


def _client():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def set_thumbnail(video_id: str, image: Path) -> None:
    """맞춤 섬네일 지정. 쇼츠는 유튜브가 영상 처리를 끝낸 뒤에 불러야 적용된다."""
    from googleapiclient.http import MediaFileUpload

    _client().thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(image), mimetype="image/png")).execute()


def upload(short: Short, video: Path, script: Path) -> str:
    from googleapiclient.http import MediaFileUpload

    yt = _client()
    body = {
        "snippet": {
            "title": title(short, script),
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
