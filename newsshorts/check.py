"""렌더링 전에 원고를 점검한다. 문제가 있으면 예외를 던져 작업을 멈춘다."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from .schema import Short

CPS = 8.0          # 실제 측정: 말 빠르기 1.12배에서 초당 약 8글자(장 사이 틈 포함)
MAX_SECONDS = 70   # 1분을 꽉 채우되 조금 넘는 건 괜찮다(쇼츠 상한은 3분)


def estimate_seconds(short: Short) -> float:
    return sum(max(3.0, len(s.say) / CPS) for s in short.slides)


def check(short: Short) -> list[str]:
    """경고 목록을 돌려준다. 치명적인 문제는 ValueError."""
    warnings: list[str] = []
    secs = estimate_seconds(short)
    if secs > MAX_SECONDS:
        raise ValueError(f"예상 길이 {secs:.0f}초가 {MAX_SECONDS}초를 넘어요. 대본을 줄여 주세요.")
    hook = short.slides[0].say
    if len(hook) > 60:
        warnings.append("첫 문장이 길어요. 3초 안에 끝나는 한 문장이 좋아요.")
    items = [s for s in short.slides if s.kind == "item"]
    if not 1 <= len(items) <= 5:
        raise ValueError("뉴스 항목은 1~5개여야 해요")
    names = [s.chapter or s.highlight or s.tag or "" for s in items]
    if sum(len(n) for n in names) > 22:
        raise ValueError(f"챕터 이름이 길어 한 줄에 안 들어가요(합계 22자까지): {names}")
    if secs < 45 and short.edition == "main":
        warnings.append(f"예상 길이 {secs:.0f}초예요. 1분에 가깝게 소식을 더 넣어 주세요.")
    _check_security_split(short, items)
    return warnings


SPLIT_RULE_FROM = "2026-12-29"          # 보안 편 분리 규칙은 이 날짜 원고부터
SECURITY_CHECK_PREFIX = "지금 확인:"   # 보안 편 항목마다 이 말로 시작하는 본문 줄 하나


def mentions_security_edition(text: str) -> bool:
    """본편 안내 문구: '보안'과 '따로/별도'와 '쇼츠/영상'이 함께 있어야 한다."""
    return "보안" in text and bool(re.search(r"따로|별도", text)) and bool(re.search(r"쇼츠|영상|편", text))


def _check_security_split(short: Short, items) -> None:
    sec = [s for s in items if s.tag == "보안"]
    if short.edition == "security":
        if any(s.kind == "notice" for s in short.slides):
            raise ValueError("보안 편에는 notice 장을 넣지 않아요")
        if short.security_split is not None:
            raise ValueError("security_split은 본편에만 써요")
        if not 3 <= len(items) <= 5:
            raise ValueError("보안 편은 보안 소식 3~5개여야 해요")
        if len(sec) != len(items):
            raise ValueError("보안 편에는 tag가 '보안'인 소식만 넣어요")
        for s in items:
            if not any(b.startswith(SECURITY_CHECK_PREFIX) for b in s.body):
                raise ValueError(f"보안 편 소식마다 '{SECURITY_CHECK_PREFIX} …' 본문 줄이 하나 있어야 해요: {s.title}")
        return
    notices = [k for k, s in enumerate(short.slides) if s.kind == "notice"]
    # 보안이 딱 3개이고 일반 소식이 1~2개면 합쳐도 4~5개라 영상 하나로 간다
    if short.security_split:
        if short.security_split == 3 and len(items) <= 2:
            raise ValueError("보안 3개에 일반 소식이 1~2개면 나누지 말고 본편 하나(4~5개)로 합쳐요")
        if sec:
            raise ValueError("보안 편을 따로 만들면 본편에는 보안 소식을 넣지 않아요")
        # 안내는 첫 3초 훅을 건드리지 않고, 인트로 바로 다음·첫 소식 바로 앞 장(kind notice)에 둔다
        if notices != [1] or short.slides[2].kind != "item":
            raise ValueError("보안 편을 따로 만들었으면 인트로 바로 다음, 첫 소식 바로 앞에 kind 'notice' 장이 하나 있어야 해요")
        if not mentions_security_edition(short.slides[1].say):
            raise ValueError("notice 장 say에 '오늘 보안 소식이 N개 나와서 보안 쇼츠를 따로 만들어 뒀어요. "
                             "거기서 확인해 주세요' 같은 안내가 있어야 해요")
        return
    if notices:
        raise ValueError("notice 장은 보안 편을 따로 만든 날(security_split) 본편에만 써요")
    elif len(sec) >= 3 and not (len(sec) == 3 and 1 <= len(items) - 3 <= 2) and short.date >= SPLIT_RULE_FROM:
        raise ValueError(f"보안 소식이 {len(sec)}개예요. 3개 이상이면 보안 편(YYYY-MM-DD-security.json)으로 따로 빼요")


def check_file(path: Path) -> Short:
    """파일 이름 규칙까지 본다. 보안 편은 YYYY-MM-DD-security.json, 본편은 YYYY-MM-DD.json.
    본편이 security_split을 쓰면 같은 날짜 보안 편 파일이 함께 있어야 한다."""
    short = Short.model_validate(json.loads(path.read_text(encoding="utf-8")))
    want = f"{short.date}-security" if short.edition == "security" else short.date
    if path.stem != want:
        raise ValueError(f"파일 이름은 {want}.json 이어야 해요 (지금 {path.name})")
    if short.edition == "main" and short.security_split:
        pair = path.with_name(f"{short.date}-security.json")
        if not pair.exists():
            raise ValueError(f"본편이 보안 편을 안내하는데 {pair.name} 이 없어요. 두 파일을 같이 올려요")
    for w in check(short):
        print(f"주의({path.name}):", w)
    return short


if __name__ == "__main__":
    for f in sys.argv[1:]:
        check_file(Path(f))
        print(f"검사 통과: {f}")
