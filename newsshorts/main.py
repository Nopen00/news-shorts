"""사용법:
  python -m newsshorts.main shorts/2026-12-22.json            # 영상만 만들기(out/ 폴더)
  python -m newsshorts.main shorts/2026-12-22.json --upload   # 만들고 유튜브에 비공개로 올리기
  python -m newsshorts.main shorts/2026-12-22.json --engine pil --font /path/font.ttf   # 브라우저 없이 시험
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .check import check
from .notify import notify
from .render import render_html, render_pil
from .schema import Short
from .tts import synthesize
from .upload import description, title, upload
from .video import build


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=Path)
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--engine", choices=["html", "pil"], default="html")
    ap.add_argument("--font", default="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    ap.add_argument("--upload", action="store_true")
    a = ap.parse_args(argv)

    short = Short.model_validate(json.loads(a.script.read_text(encoding="utf-8")))
    for w in check(short):
        print("주의:", w)
    out = a.out / short.date
    images = render_html(short, out / "slides") if a.engine == "html" else render_pil(short, out / "slides", a.font)
    voices = synthesize(short, out / "voice")
    video = out / f"shorts-{short.date}.mp4"
    secs = build(images, voices, video)
    (out / "youtube.txt").write_text(f"{title(short)}\n\n{description(short)}\n", encoding="utf-8")
    print(f"영상 완성: {video} ({secs:.1f}초)")

    if a.upload:
        vid = upload(short, video)
        msg = f"{short.date} 쇼츠를 비공개로 올렸어요. 확인 후 공개로 바꿔 주세요: https://studio.youtube.com/video/{vid}/edit"
        print(msg)
        notify(msg)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Exception as e:  # 실패하면 알리고 멈춘다
        notify(f"쇼츠 만들기 실패: {type(e).__name__}: {e}")
        raise
