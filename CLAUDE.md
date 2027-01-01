# 목표
매일 저녁 개발자 뉴스 브리핑 원고(JSON)를 1분 안쪽 세로 영상(유튜브 쇼츠)으로 만들어 **비공개로** 올린다.
공개 전환은 사용자가 유튜브 스튜디오에서 직접 한다.

# 완료 기준
- 원고 커밋 → 영상 → 비공개 업로드 → 디스코드 알림이 GitHub Actions에서 7일 연속 성공

# 상태
개발 중   (목표를 채우면 "유지보수"로 바꾼다)

# 구조
흐름: `shorts/YYYY-MM-DD.json`(보안 소식이 3개 이상이면 `YYYY-MM-DD-security.json`도 함께. 단, 보안 3개에 일반 1~2개면 본편 하나) → `check` → `tts` → `render` → `video` → `upload` → `notify` (순서는 `newsshorts/main.py`)

- `newsshorts/schema.py`: 원고 형식. `prompts/shorts_script.md`: 원고 작성 규칙
- `newsshorts/check.py`: 예상 길이·항목 수 점검. `newsshorts/timing.py`: 단어별 자막 시간 어림
- `newsshorts/render.py` + `templates/`: `reel`(기본, 움직이는 화면)과 `card`(멈춘 화면)
- `assets/mascots/`: 도마뱀 그림 `{green|blue}-{basic|point|surprise}.png`(영상에 쓰는 것, 투명 배경). 같은 이름 `.svg`는 PNG가 없을 때 쓰는 예전 그림, `nanobanana/`는 원본 시안
- `reviews/`: 빌드가 남기는 장면 모음(`frames/`)과 날짜별 리뷰
- `docs/`: 유튜브 앱 게시용 홈페이지·개인정보처리방침
- `scripts/save_videos.py`: 아티팩트(14일 보관) 영상을 PC의 `videos/날짜/`로 받기. `videos/`는 커밋하지 않는다
- 디스코드 알림 순서: ① 영상마다 완성 알림(`main.py`) → ② 사용량 정리(`scripts/usage_report.py`: TTS, 유튜브 할당량, PC 세 AI·원고 사용량 `rankings/날짜.usage.json`) → ③ 5인 리뷰(`reviews/날짜.md`가 올라오면 `review-notify.yml`). 노션(`NOTION_TOKEN`, `NOTION_DATABASE_ID`)에는 영상마다 한 줄을 만들고 ②③을 그 줄에 덧붙인다(`newsshorts/notion_log.py`). 시크릿이 없으면 그 단계는 조용히 건너뛴다. `notify-test.yml`(손으로 실행)은 지난 날짜로 ①②③을 [시험]으로 다시 보낸다
- `scripts/set_thumbnail.py`: 날짜와 "개발자 뉴스"/"개발자 보안 뉴스"가 크게 나오는 섬네일(`render_thumbnail`)을 만들어 유튜브에 지정. `shorts.yml` 끝에서 자동 실행, 지난 영상은 `thumbnail.yml`(손으로 실행)
- `.github/workflows/shorts.yml`: 영상 제작·업로드. `voice-samples.yml`: 목소리 샘플(손으로 실행)

# 확인 방법
자동 테스트는 없다. 샘플 원고로 돌려 본다(ffmpeg, Playwright Chromium 필요, 결과는 `out/`).

```bash
python -m newsshorts.main shorts/2026-12-22.json
```

`GOOGLE_TTS_API_KEY`가 없으면 무음으로 만들어지고, 있으면 실제 TTS를 호출한다.

# 주의할 점
- main에 `shorts/*.json`을 추가·수정해 push하면 Actions가 돌아 유튜브에 실제로 올라간다(변수 `AUTO_UPLOAD=false`면 영상만 제작). 기존 원고를 고쳐도 새 영상이 또 올라간다.
- push 한 번에 마지막 커밋에 든 원고만 처리된다(본편+보안 편은 한 커밋에 같이). Actions가 main에 `reviews/frames` 커밋을 올리므로 작업 전에 pull 한다. 원고 커밋에 `[skip ci]`를 붙이면 영상이 안 만들어진다.
- 로컬에서도 `--upload`는 실제 업로드다. 사용자가 요청할 때만 쓴다. 공개 범위 기본값 `private`은 바꾸지 않는다.
- 키·토큰(`client_secret*.json`, `token*.json`, `.env`, Actions Secrets)은 커밋하거나 출력하지 않는다. `scripts/get_youtube_token.py`는 토큰을 화면에 찍으므로 사용자가 직접 실행한다.
- 원고 형식을 바꾸면 `schema.py`, `prompts/shorts_script.md`, 템플릿, 샘플 원고를 함께 맞춘다.
- 길이(예상 70초)·글자 넘침·출처 누락은 일부러 멈추게 한 점검이다. 점검을 풀지 말고 원고를 줄이거나 고친다.
- 기사 문장·사진·영상·로고는 쓰지 않는다. 숫자·날짜·버전은 원문과 대조한다. 배경음악은 저작권이 확인된 곡만 쓴다.
