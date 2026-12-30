"""알림 ③: 5인 시청자 리뷰(reviews/날짜.md)를 디스코드로 보내고, 노션의 그날 영상 줄에 덧붙인다.

    python scripts/review_notify.py reviews/2026-12-30.md [--test]

표준 라이브러리만 쓴다(리뷰 알림 워크플로는 패키지를 설치하지 않는다).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from newsshorts import notion_log  # noqa: E402
from newsshorts.notify import notify  # noqa: E402


def main(md: Path, prefix: str = "") -> None:
    text = md.read_text(encoding="utf-8").strip()
    day = md.stem[:10]
    notify(prefix + text)
    for f in sorted((Path("reviews") / "frames").glob(f"{day}*.result.json")):
        res = json.loads(f.read_text(encoding="utf-8"))
        if res.get("title"):
            notion_log.log(res["title"], prefix + "③ 5인 시청자 리뷰", text, stage="리뷰")
    print(f"보냄: {md}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--test"]
    for a in args:
        main(Path(a), "[시험] " if "--test" in sys.argv else "")
