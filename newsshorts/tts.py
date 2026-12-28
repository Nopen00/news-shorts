"""장마다 한국어 음성 파일을 만든다.

Google Cloud Text-to-Speech REST API를 API 키로 부른다(환경 변수 GOOGLE_TTS_API_KEY).
키가 없으면 예상 길이만큼 무음을 만들어 흐름만 시험한다.
"""
from __future__ import annotations

import base64
import json
import os
import re
from html import escape
import subprocess
from pathlib import Path

import requests

from .check import CPS
from .schema import Short

API = "https://texttospeech.googleapis.com/v1/text:synthesize"
API_MARKS = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"   # 단어 시각(timepoint)은 v1beta1만 준다
DEFAULT_VOICE = "ko-KR-Wavenet-D"   # 바꾸려면 TTS_VOICE 환경 변수 (예: ko-KR-Neural2-A)


def _duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def _silence(path: Path, seconds: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-t", f"{seconds:.2f}", "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)


USAGE = {"requests": 0, "billed_chars": 0}   # 이번 실행에서 구글에 보낸 양


def _bill(text: str) -> None:
    """구글 가격표: 공백·줄바꿈 포함 모든 글자와 SSML 태그가 과금되지만 <mark> 태그는 빠진다."""
    USAGE["requests"] += 1
    USAGE["billed_chars"] += len(re.sub(r"<mark\b[^>]*/>", "", text))


def marks_path(voice: Path) -> Path:
    """음성 파일 옆에 두는 단어 시작 시각 파일. 없으면 자막은 글자 수로 어림잡는다."""
    return voice.with_suffix(".marks.json")


def _ssml(say: str) -> str:
    """단어마다 <mark name="wN"/>를 앞에 붙인다. 구글이 각 표시를 읽은 시각을 돌려준다."""
    return "<speak>" + " ".join(f'<mark name="w{i}"/>{escape(w)}' for i, w in enumerate(say.split())) + "</speak>"


def _with_marks(key: str, say: str, voice: str, rate: float) -> tuple[bytes, list[float]] | None:
    body = {
        "input": {"ssml": _ssml(say)},
        "voice": {"languageCode": "ko-KR", "name": voice},
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate, "sampleRateHertz": 48000},
        "enableTimePointing": ["SSML_MARK"],
    }
    _bill(body["input"]["ssml"])
    r = requests.post(API_MARKS, params={"key": key}, json=body, timeout=60)
    if r.status_code != 200:
        print(f"단어 시각 받기 실패({r.status_code}), 글자 수로 어림잡아요: {r.text[:160]}")
        return None
    data = r.json()
    tp = {t.get("markName"): float(t.get("timeSeconds", 0)) for t in data.get("timepoints", [])}
    n = len(say.split())
    if len(tp) < n:
        print(f"단어 시각이 {len(tp)}/{n}개만 와서 글자 수로 어림잡아요")
        return None
    return base64.b64decode(data["audioContent"]), [tp[f"w{i}"] for i in range(n)]


def synthesize(short: Short, out_dir: Path) -> list[tuple[Path, float]]:
    key = os.environ.get("GOOGLE_TTS_API_KEY", "").strip()
    voice = os.environ.get("TTS_VOICE", "").strip() or DEFAULT_VOICE
    rate = float(os.environ.get("TTS_RATE", "").strip() or "1.12")
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for i, slide in enumerate(short.slides):
        path = out_dir / f"voice{i:02d}.mp3"
        got = _with_marks(key, slide.say, voice, rate) if key else None
        if got:
            audio, starts = got
            path.write_bytes(audio)
            marks_path(path).write_text(json.dumps(starts), encoding="utf-8")
        elif key:
            body = {
                "input": {"text": slide.say},
                "voice": {"languageCode": "ko-KR", "name": voice},
                "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate, "sampleRateHertz": 48000},
            }
            _bill(slide.say)
            r = requests.post(API, params={"key": key}, json=body, timeout=60)
            if r.status_code != 200:
                raise RuntimeError(f"TTS 실패({r.status_code}): {r.text[:300]}")
            path.write_bytes(base64.b64decode(r.json()["audioContent"]))
        else:
            _silence(path, max(3.0, len(slide.say) / CPS))
        results.append((path, _duration(path)))
    if key:
        u = USAGE["billed_chars"]
        print(f"TTS 사용량: 요청 {USAGE['requests']}번, 과금 글자 {u}자, 목소리 {voice}. "
              f"하루 1편 30일이면 {u * 30}자(월 무료 400만 자의 {u * 30 / 4_000_000:.2%})")
        (out_dir / "tts_usage.json").write_text(json.dumps({"voice": voice, **USAGE}), encoding="utf-8")
    return results
