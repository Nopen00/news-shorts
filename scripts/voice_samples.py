"""한국어 TTS 목소리 목록을 받아, 목소리마다 같은 문장 샘플을 만들어 로그에 base64로 찍는다.

손으로 돌리는 시험용(voice-samples 워크플로). 키 값은 찍지 않는다.
무료 한도가 있는 등급(Standard, WaveNet, Neural2, Chirp 3 HD, Chirp HD, Polyglot)만 만든다.
"""
import base64
import os
import sys

import requests

KEY = os.environ.get("GOOGLE_TTS_API_KEY", "").strip()
TEXT = os.environ.get("SAMPLE_TEXT", "").strip() or "12월 22일 개발자 뉴스, 1분 안에 3개만 짚어볼게요."
FREE_TIERS = ("Chirp3-HD", "Chirp-HD", "Neural2", "Wavenet", "Standard", "Polyglot")

if not KEY:
    sys.exit("GOOGLE_TTS_API_KEY 가 없어요")

r = requests.get("https://texttospeech.googleapis.com/v1/voices", params={"languageCode": "ko-KR", "key": KEY}, timeout=60)
r.raise_for_status()
voices = [v for v in r.json().get("voices", []) if "ko-KR" in v.get("languageCodes", [])]
print(f"VOICECOUNT\t{len(voices)}")
for v in sorted(voices, key=lambda v: v["name"]):
    name = v["name"]
    tier = next((t for t in FREE_TIERS if f"-{t}-" in name), None)
    if not tier:
        print(f"SKIP\t{name}")
        continue
    body = {"input": {"text": TEXT}, "voice": {"languageCode": "ko-KR", "name": name},
            "audioConfig": {"audioEncoding": "MP3"}}
    s = requests.post("https://texttospeech.googleapis.com/v1/text:synthesize", params={"key": KEY}, json=body, timeout=60)
    if s.status_code != 200:
        print(f"FAIL\t{name}\t{s.status_code}\t{s.text[:150]!r}")
        continue
    audio = s.json()["audioContent"]
    print(f"VOICE\t{name}\t{tier}\t{v.get('ssmlGender', '')}\t{len(base64.b64decode(audio))}\t{audio}")
print("DONE")
