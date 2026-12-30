"""알림 ②: 오늘 영상 사용량 정리를 디스코드로 보낸다(DISCORD_WEBHOOK_URL 이 없으면 화면에만 찍는다).

    python scripts/usage_report.py shorts/2026-12-30.json shorts/2026-12-30-security.json

읽는 것: out/<원고 이름>/tts.json(구글 TTS), out/<원고 이름>/result.json(업로드 여부),
rankings/<날짜>.usage.json(PC에서 세 AI 순위·원고 작성에 쓴 양, 있으면).
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from newsshorts import notion_log  # noqa: E402
from newsshorts.notify import notify  # noqa: E402

FREE_CHARS = 4_000_000      # WaveNet 월 무료 글자 수
USD_PER_M = 4               # 무료를 넘으면 100만 자당


FRAMES = Path("reviews") / "frames"


def read_any(key: str, name: str) -> dict:
    """빌드 중이면 out/원고이름/, 지난 영상이면 reviews/frames/원고이름.* 에서 읽는다."""
    return read(Path("out") / key / f"{name}.json") or read(FRAMES / f"{key}.{name}.json") or {}


def read(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def n(x) -> str:
    return f"{x:,.0f}" if isinstance(x, (int, float)) else "-"


def ai_lines(day: dict) -> list[str]:
    total: dict[str, dict[str, dict]] = {}
    for rnd in day.get("rounds", {}).values():
        for stage, by_ai in rnd.items():
            for ai, u in by_ai.items():
                t = total.setdefault(stage, {}).setdefault(ai, {})
                for k, v in u.items():
                    t[k] = t.get(k, 0) + v
    out = []
    for stage, name in (("rank", "뉴스 순위"), ("script", "원고 작성")):
        for ai, u in total.get(stage, {}).items():
            if "input_tokens" in u or "output_tokens" in u:
                part = (f"입력 {n(u.get('input_tokens', 0) + u.get('cache_read_tokens', 0) + u.get('cache_write_tokens', 0))}"
                        f" · 출력 {n(u.get('output_tokens', 0))} 토큰")
                if u.get("cost_usd"):
                    part += f" · 약 ${u['cost_usd']:.3f}(API 가격 기준)"
            else:
                toks = {k: v for k, v in u.items() if "token" in k.lower()}
                part = " · ".join(f"{k} {n(v)}" for k, v in toks.items()) if toks else \
                    f"글자 {n(u.get('prompt_chars', 0))}자 보냄 · {n(u.get('answer_chars', 0))}자 받음(토큰 수 안 줌)"
            out.append(f"- {name} {ai}: {n(u.get('calls'))}번, {part}")
    return out


def main(files: list[str], prefix: str = "") -> str:
    keys = [Path(f).stem for f in files]
    day = keys[0][:10]
    d = date.fromisoformat(day)
    lines = [f"{d.month}월 {d.day}일 영상 사용량 정리"]
    chars = reqs = uploads = 0
    for k in keys:
        tts = read_any(k, "tts")
        u = tts.get("tts_usage", {})
        res = read_any(k, "result")
        label = "보안 편" if k.endswith("-security") else "본편"
        chars += u.get("billed_chars", 0)
        reqs += u.get("requests", 0)
        uploads += 1 if res.get("video_id") else 0
        lines.append(f"- {label}: {res.get('seconds', '-')}초, 구글 TTS {u.get('requests', 0)}번 · {n(u.get('billed_chars', 0))}자")
    month = chars * 30
    lines.append(f"- 구글 TTS 합계: {reqs}번 · {n(chars)}자. 매일 이만큼이면 한 달 {n(month)}자로, "
                 f"WaveNet 월 무료 {n(FREE_CHARS)}자의 {month / FREE_CHARS:.2%}"
                 + (f"(넘는 만큼 약 ${(month - FREE_CHARS) / 1e6 * USD_PER_M:.2f})" if month > FREE_CHARS else "(요금 0원)"))
    lines.append(f"- 유튜브 업로드: {uploads}번 = 할당량 {uploads}단위(업로드는 하루 100번까지, 다른 호출은 하루 1만 단위)")
    ai = read(Path("rankings") / f"{day}.usage.json")
    if ai:
        lines += ai_lines(ai)
    else:
        lines.append("- 세 AI(PC) 사용량: 오늘 기록 파일이 없어요")
    text = "\n".join(lines)
    print(text)
    notify(prefix + text)
    for k in keys:                                  # 노션: 영상마다 그 줄에 덧붙인다
        res = read_any(k, "result")
        if res.get("title"):
            notion_log.log(res["title"], prefix + "② 사용량", "\n".join(lines[1:]), stage="사용량")
    return text


if __name__ == "__main__":
    args = sys.argv[1:]
    pre = ""
    if args and args[0] == "--test":
        pre, args = "[시험] ", args[1:]
    main(args, pre)
