"""렌더링 전에 원고를 점검한다. 문제가 있으면 예외를 던져 작업을 멈춘다."""
from __future__ import annotations

from .schema import Short

CPS = 6.5          # 한국어 낭독 속도 추정(초당 글자)
MAX_SECONDS = 60   # 1분 안쪽을 목표로 한다(쇼츠 상한은 3분)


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
    return warnings
