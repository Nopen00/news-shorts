"""음성 길이로 단어별 시간을 어림잡고, 화면 자막 묶음(한 줄)을 만든다.

TTS가 단어 시간을 주지 않아도 되도록, 한 장의 음성 길이를 글자 수 비율로 나눈다.
말 앞뒤의 짧은 틈(LEAD, TAIL)은 빼고 나눈다.
"""
from __future__ import annotations

LEAD = 0.12      # 음성 시작 전 조용한 시간(초)
TAIL = 0.15      # 음성 끝의 조용한 시간(초)
LINE_CHARS = 13  # 자막 한 줄에 넣을 최대 글자 수(공백 제외)


def word_times(say: str, duration: float) -> list[dict]:
    """[{w, s, e}] : 단어, 시작 초, 끝 초"""
    words = say.split()
    if not words:
        return []
    weights = [max(1, len(w)) + 0.6 for w in words]   # 띄어쓰기 사이 쉼을 조금 더한다
    span = max(0.5, duration - LEAD - TAIL)
    unit = span / sum(weights)
    out, t = [], LEAD
    for w, k in zip(words, weights):
        out.append({"w": w, "s": round(t, 3), "e": round(t + k * unit, 3)})
        t += k * unit
    return out


def word_times_from_marks(say: str, starts: list[float], duration: float) -> list[dict]:
    """구글이 준 단어 시작 시각으로 [{w, s, e}]를 만든다. 끝은 다음 단어 시작(마지막은 음성 끝)."""
    words = say.split()
    out = []
    for i, w in enumerate(words):
        s = starts[i]
        e = starts[i + 1] if i + 1 < len(words) else max(s + 0.2, duration - TAIL)
        out.append({"w": w, "s": round(s, 3), "e": round(max(e, s + 0.05), 3)})
    return out


def chunks(words: list[dict]) -> list[dict]:
    """자막 줄 묶음 [{s, e, words:[...]}]. 문장부호에서 끊고, 길면 나눈다."""
    out: list[dict] = []
    cur: list[dict] = []
    n = 0
    for w in words:
        size = len(w["w"])
        if cur and n + size > LINE_CHARS:
            out.append(cur)
            cur, n = [], 0
        cur.append(w)
        n += size
        if w["w"][-1] in ".,?!。":
            out.append(cur)
            cur, n = [], 0
    if cur:
        out.append(cur)
    return [{"s": c[0]["s"], "e": c[-1]["e"], "words": c} for c in out]
