"""렌더링 전에 원고를 점검한다. 문제가 있으면 예외를 던져 작업을 멈춘다."""
from __future__ import annotations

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
    if secs < 45:
        warnings.append(f"예상 길이 {secs:.0f}초예요. 1분에 가깝게 소식을 더 넣어 주세요.")
    return warnings
