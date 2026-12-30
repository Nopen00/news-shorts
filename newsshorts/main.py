"""사용법:
  python -m newsshorts.main shorts/2026-12-22.json            # 영상만 만들기(out/ 폴더)
  python -m newsshorts.main shorts/2026-12-22.json --upload   # 만들고 유튜브에 비공개로 올리기
  python -m newsshorts.main shorts/2026-12-22.json --style card   # 예전처럼 멈춘 카드 영상
  python -m newsshorts.main shorts/2026-12-22.json --engine pil --font /path/font.ttf   # 브라우저 없이 시험(카드)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .check import check_file
from . import notion_log
from .notify import notify
from .render import render_html, render_motion, render_pil
from .schema import Short
from .tts import synthesize
from .upload import description, title, upload
from .video import GAP, bgm_path, build, join


def _write_tts_log(short: Short, voices, path: Path) -> None:
    """리뷰용 음성 시간 기록: 장마다 영상 속 시작 초, 음성 길이, 단어별 시작 초(영상 기준), TTS 사용량."""
    from .tts import USAGE, marks_path
    slides, t = [], 0.0
    for i, (s, (voice, dur)) in enumerate(zip(short.slides, voices, strict=True)):
        mp = marks_path(voice)
        starts = json.loads(mp.read_text()) if mp.exists() else None
        words = s.say.split()
        name = s.chapter or {"hook": "인트로", "notice": "보안 편 안내", "outro": "끝"}.get(s.kind) or s.title[:12]
        slides.append({
            "no": i + 1, "kind": s.kind, "name": name,
            "start": round(t, 2), "voice_seconds": round(dur, 2), "chars": len(s.say), "say": s.say,
            "word_starts": [{"w": w, "s": round(t + st, 2)} for w, st in zip(words, starts)] if starts else None,
        })
        t += dur + GAP
    path.write_text(json.dumps({"date": short.date, "total_seconds": round(t, 2), "tts_usage": dict(USAGE),
                                "slides": slides}, ensure_ascii=False, indent=1), encoding="utf-8")


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=Path)
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--engine", choices=["html", "pil"], default="html")
    ap.add_argument("--font", default="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    ap.add_argument("--style", choices=["reel", "card"], default=os.environ.get("SHORTS_STYLE", "").strip() or "reel",
                    help="reel: 움직이는 화면+단어별 자막(기본), card: 멈춘 카드")
    ap.add_argument("--upload", action="store_true")
    a = ap.parse_args(argv)

    short = check_file(a.script)
    key = a.script.stem                     # 2026-12-29 또는 2026-12-29-security
    out = a.out / key
    voices = synthesize(short, out / "voice")
    video = out / f"shorts-{key}.mp4"
    if a.style == "reel" and a.engine == "html":
        segs = render_motion(short, voices, out / "slides", GAP)
        secs = join(segs, video, bgm_path())
    else:
        images = render_html(short, out / "slides") if a.engine == "html" else render_pil(short, out / "slides", a.font)
        secs = build(images, voices, video)
    _write_tts_log(short, voices, out / "tts.json")
    (out / "youtube.txt").write_text(f"{title(short, a.script)}\n\n{description(short)}\n", encoding="utf-8")
    print(f"영상 완성: {video} ({secs:.1f}초)")

    (out / "result.json").write_text(json.dumps({"key": key, "title": title(short, a.script), "seconds": round(secs, 1),
                                                 "video_id": None}, ensure_ascii=False), encoding="utf-8")
    label = "보안 편" if short.edition == "security" else "본편"
    if a.upload and not all(os.environ.get(k, "").strip() for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        msg = f"{key} 쇼츠 영상은 만들었지만, 유튜브 토큰이 없어서 업로드는 건너뛰었어요."
        print(msg)
        notify(msg)
    elif a.upload:
        vid = upload(short, video, a.script)
        (out / "result.json").write_text(json.dumps({"key": key, "title": title(short, a.script), "seconds": round(secs, 1),
                                                     "video_id": vid}, ensure_ascii=False), encoding="utf-8")
        print(f"{key} 쇼츠를 비공개로 올렸어요. 확인 후 공개로 바꿔 주세요: https://studio.youtube.com/video/{vid}/edit")
        # 알림 ①: 영상마다 끝나는 대로 바로(디스코드), 노션에는 이 영상 줄을 만든다
        studio = f"https://studio.youtube.com/video/{vid}/edit"
        notify(f"영상이 다 만들어졌어요. 한번 확인해 보세요.\n[{label}] {title(short, a.script)}\n{secs:.0f}초 · 비공개\n{studio}")
        notion_log.log(title(short, a.script), "① 영상 완성", f"{secs:.0f}초 · 비공개 업로드\n{studio}",
                       date=short.date, edition=label, url=studio, seconds=round(secs, 1), stage="영상 완성")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Exception as e:  # 실패하면 알리고 멈춘다
        notify(f"쇼츠 만들기 실패: {type(e).__name__}: {e}")
        raise
