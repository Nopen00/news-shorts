"""날짜와 '개발자 뉴스'/'개발자 보안 뉴스'가 크게 나오는 섬네일을 만들어 유튜브 쇼츠에 지정한다.

    python scripts/set_thumbnail.py shorts/2026-12-30.json shorts/2026-12-30-security.json            # 그림만 만든다
    python scripts/set_thumbnail.py --set [--wait 300] shorts/2026-12-30.json                         # 유튜브에도 지정

영상 ID는 out/<원고 이름>/result.json(방금 만든 영상)이나 reviews/frames/<원고 이름>.result.json(지난 영상)에서 읽는다.
섬네일이 안 돼도 영상은 이미 올라가 있으므로 빌드를 실패시키지 않고 알리기만 한다.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from newsshorts.notify import notify  # noqa: E402
from newsshorts.render import render_thumbnail  # noqa: E402
from newsshorts.schema import Short  # noqa: E402
from newsshorts.upload import set_thumbnail  # noqa: E402


def video_id(key: str) -> str | None:
    for p in (ROOT / "out" / key / "result.json", ROOT / "reviews" / "frames" / f"{key}.result.json"):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8")).get("video_id")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scripts", nargs="+", type=Path)
    ap.add_argument("--set", action="store_true", help="유튜브 영상에 지정하기")
    ap.add_argument("--wait", type=int, default=0, help="지정하기 전에 기다릴 초(유튜브 영상 처리 시간)")
    a = ap.parse_args()

    made = []
    for f in a.scripts:
        try:
            made.append((f.stem, render_thumbnail(Short.model_validate_json(f.read_text(encoding="utf-8")),
                                                  ROOT / "out" / f.stem / f"thumbnail-{f.stem}.png")))
            print(f"섬네일 만듦: {made[-1][1]}")
        except Exception as e:
            print(f"{f.stem} 섬네일 만들기 실패: {type(e).__name__}: {e}")
            notify(f"{f.stem} 섬네일을 만들지 못했어요. 영상은 그대로 올라가 있어요.")
    todo = [(k, img, video_id(k)) for k, img in made] if a.set else []
    todo = [x for x in todo if x[2]]                    # 업로드를 안 한 영상은 건너뛴다
    if todo:
        # ponytail: 지금 토큰(youtube.upload)으로는 처리 상태를 조회할 수 없어서 정해진 시간만 기다린다.
        # 적용이 안 되는 날이 있으면 youtube.readonly 권한으로 토큰을 다시 받아 processingStatus 를 확인하게 바꾼다.
        time.sleep(a.wait)
    for key, img, vid in todo:
        try:
            set_thumbnail(vid, img)
            print(f"{key} 섬네일 지정 요청 성공({vid})")
        except Exception as e:
            print(f"{key} 섬네일 지정 실패: {type(e).__name__}: {e}")
            notify(f"{key} 섬네일을 지정하지 못했어요. 채널 전화번호 인증(youtube.com/verify)을 확인해 주세요.\n"
                   f"직접 넣기: https://studio.youtube.com/video/{vid}/edit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
