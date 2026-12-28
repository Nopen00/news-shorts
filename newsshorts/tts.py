"""장마다 한국어 음성 파일을 만든다.

Google Cloud Text-to-Speech REST API를 API 키로 부른다(환경 변수 GOOGLE_TTS_API_KEY).
키가 없으면 예상 길이만큼 무음을 만들어 흐름만 시험한다.
"""
from __future__ import annotations

import base64
import os
import subprocess
from pathlib import Path

import requests

from .check import CPS
from .schema import Short

API = "https://texttospeech.googleapis.com/v1/text:synthesize"
DEFAULT_VOICE = "ko-KR-Neural2-C"   # 바꾸려면 TTS_VOICE 환경 변수 (예: ko-KR-Neural2-A)


def _duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def _silence(path: Path, seconds: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-t", f"{seconds:.2f}", "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)


def synthesize(short: Short, out_dir: Path) -> list[tuple[Path, float]]:
    key = os.environ.get("GOOGLE_TTS_API_KEY", "").strip()
    voice = os.environ.get("TTS_VOICE", "").strip() or DEFAULT_VOICE
    rate = float(os.environ.get("TTS_RATE", "").strip() or "1.12")
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for i, slide in enumerate(short.slides):
        path = out_dir / f"voice{i:02d}.mp3"
        if key:
            body = {
                "input": {"text": slide.say},
                "voice": {"languageCode": "ko-KR", "name": voice},
                "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate, "sampleRateHertz": 48000},
            }
            r = requests.post(API, params={"key": key}, json=body, timeout=60)
            if r.status_code != 200:
                raise RuntimeError(f"TTS 실패({r.status_code}): {r.text[:300]}")
            path.write_bytes(base64.b64decode(r.json()["audioContent"]))
        else:
            _silence(path, max(3.0, len(slide.say) / CPS))
        results.append((path, _duration(path)))
    return results
