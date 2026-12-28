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

from .check import check
from .notify import notify
from .render import render_html, render_motion, render_pil
from .schema import Short
from .tts import synthesize
from .upload import description, title, upload
from .video import GAP, bgm_path, build, join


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

    short = Short.model_validate(json.loads(a.script.read_text(encoding="utf-8")))
    for w in check(short):
        print("주의:", w)
    out = a.out / short.date
    voices = synthesize(short, out / "voice")
    video = out / f"shorts-{short.date}.mp4"
    if a.style == "reel" and a.engine == "html":
        segs = render_motion(short, voices, out / "slides", GAP)
        secs = join(segs, video, bgm_path())
    else:
        images = render_html(short, out / "slides") if a.engine == "html" else render_pil(short, out / "slides", a.font)
        secs = build(images, voices, video)
    (out / "youtube.txt").write_text(f"{title(short)}\n\n{description(short)}\n", encoding="utf-8")
    print(f"영상 완성: {video} ({secs:.1f}초)")

    if a.upload and not all(os.environ.get(k, "").strip() for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        msg = f"{short.date} 쇼츠 영상은 만들었지만, 유튜브 토큰이 없어서 업로드는 건너뛰었어요."
        print(msg)
        notify(msg)
    elif a.upload:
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
