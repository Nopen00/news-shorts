# news-shorts

매일 저녁 개발자 뉴스 브리핑을 1분짜리 세로 영상(유튜브 쇼츠)으로 만들어 **비공개로** 올리는 자동화예요.
공개 전환은 항상 직접 유튜브 스튜디오에서 해요.

```
저녁 브리핑(예약 작업) ─▶ shorts/YYYY-MM-DD.json 커밋
                              │
GitHub Actions ─▶ 원고 점검 ─▶ 카드 그림(HTML+Playwright) ─▶ 한국어 음성(Google TTS)
                ─▶ MP4 합치기(ffmpeg) ─▶ 유튜브 비공개 업로드 ─▶ 디스코드 알림
```

## 폴더
| 경로 | 하는 일 |
|---|---|
| `shorts/` | 날짜별 원고 JSON. 여기 파일이 올라오면 Actions가 돌아요. 보안 소식이 3개 이상인 날은 `YYYY-MM-DD-security.json` 보안 편이 하나 더 있어요 |
| `prompts/shorts_script.md` | 저녁 브리핑이 원고를 만들 때 따르는 규칙(첫 문장, 캡션, 말투, 사실 검증) |
| `newsshorts/schema.py` | 원고 형식 |
| `newsshorts/check.py` | 길이·출처 점검(70초 넘으면 멈춤) |
| `newsshorts/render.py` | 카드 그림 만들기. 글자가 넘치면 멈춤 |
| `newsshorts/tts.py` | 음성 만들기. 키가 없으면 무음으로 시험 |
| `newsshorts/video.py` | 그림+음성 → 1080x1920 MP4 |
| `newsshorts/upload.py` | 유튜브 비공개 업로드 |
| `scripts/get_youtube_token.py` | 업로드 권한 토큰을 내 PC에서 한 번 발급 |
| `reviews/frames/` | 빌드마다 Actions가 남기는 리뷰용 장면 모음(`날짜.png`, 처음 3초는 1초마다, 그 뒤 3초마다)과 음성 시간 기록(`날짜.tts.json`). 저녁 리뷰가 이걸 보고 `reviews/날짜.md`를 쓰고, 다음 원고가 그 리뷰를 참고해요 |
| `scripts/review_frames.py` | 영상에서 장면 모음 사진 만들기 |
| `scripts/save_videos.py` | Actions가 만든 영상을 내 PC의 `videos/날짜/` 에 내려받기(git에는 안 들어감) |

## 처음 한 번 준비할 것
1. **Google Cloud 프로젝트**를 만들고 결제 수단을 등록해요(무료 한도 안이면 청구 없음).
   - Cloud Text-to-Speech API 켜기 → API 키 만들기 → 키를 Text-to-Speech API만 쓰게 제한.
   - YouTube Data API v3 켜기 → OAuth 동의 화면 설정 → OAuth 클라이언트(데스크톱 앱) 만들기.
2. 내 PC에서 `python scripts/get_youtube_token.py` 를 실행해 토큰 세 개를 받아요.
3. 이 저장소 **Settings > Secrets and variables > Actions** 에 넣어요.
   - Secrets: `GOOGLE_TTS_API_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, (선택) `DISCORD_WEBHOOK_URL`
   - Variables: (선택) `TTS_VOICE` 예: `ko-KR-Neural2-A`, `AUTO_UPLOAD` = `false` 로 두면 원고가 올라와도 영상만 만들고 업로드는 안 해요(기본은 비공개 업로드, 토큰이 없으면 자동으로 건너뜀)
4. **Actions 탭 > 뉴스 쇼츠 만들기 > Run workflow** 에서 `shorts/2026-12-22.json` 으로 시험해 보세요.
   결과 영상은 실행 화면 아래 Artifacts 에서 내려받을 수 있어요.

> OAuth 동의 화면이 "테스트" 상태면 refresh token 이 7일 뒤 만료될 수 있어요. 오래 쓰려면 "프로덕션"으로 바꿔 주세요.

## 내 PC에서 돌려 보기
```bash
pip install -r requirements.txt
python -m playwright install chromium
python -m newsshorts.main shorts/2026-12-22.json          # out/ 에 영상 생성
```

## 만든 영상을 PC에 모아 두기
Actions 결과물(Artifacts)은 14일 뒤 지워져요. PC에서 저장소 폴더를 열고 이렇게 받아 두세요.
```bash
git pull
python scripts/save_videos.py            # 아직 안 받은 영상만 videos/날짜/ 에 저장
python scripts/save_videos.py --dry-run  # 받을 목록만 보기
```
- GitHub CLI로 로그인돼 있어야 해요(`gh auth login`). 아니면 환경 변수 `GH_TOKEN`.
- `videos/2026-12-29/shorts-2026-12-29.mp4`, 보안 편이 있는 날은 `shorts-2026-12-29-security.mp4`, 유튜브 제목·설명은 `youtube-날짜.txt`
- 같은 원고를 여러 번 다시 만들었으면 성공한 빌드 중 가장 최근 것만 남겨요. 한 번 열어 본 빌드는 `videos/.seen.json` 에 적어 두고 다시 받지 않아요.
- `videos/` 는 `.gitignore` 에 있어서 커밋되지 않아요.

## 화면 방식 (reel, 기본)
릴스에서 많이 보는 느낌을 따라 만든 방식이에요. Actions에서 **style** 을 `card` 로 고르면 예전 멈춘 카드로 돌아가요.
- 어두운 점무늬 배경, 연두 강조색, 큰 굵은 제목(`highlight` 말만 강조색)
- 본문은 밝은 카드 안에서 말하는 만큼 한 줄씩 밝아져요
- 아래쪽 자막은 단어별로 나와요(지금 말하는 단어는 강조색, 아직 안 나온 단어는 흐리게). 시간은 음성 길이를 글자 수로 나눠 어림해요
- 왼쪽 아래 정보 칩(출처·기준일), 오른쪽 아래 도마뱀 진행자. 국내 소식은 초록, 해외 소식은 파랑이고, 장마다 `region`과 `pose`(basic, point, surprise)로 정해요. 그림은 `assets/mascots/`
- 배경음악: `assets/bgm.mp3` 를 넣으면 작게 깔아요(기본 볼륨 0.12, 변수 `BGM_VOLUME`). **저작권이 확인된 곡만** 넣어 주세요
- 변수(선택): `TTS_RATE`(기본 1.12), `MOTION_FPS`(기본 30, 줄이면 빨리 만들어져요), `SHORTS_STYLE`
- 설명란: `caption` → `cta`(저장·공유 한 줄) → `※ note` → 출처 목록 순서로 들어가요

## 지키는 것
- 기사 문장, 사진, 영상, 로고는 쓰지 않고 내 말로 요약해요. 출처와 원문 링크는 설명란에 자동으로 들어가요.
- 업로드는 항상 비공개(`YT_PRIVACY` 기본 private). 공개는 직접 해요.
- 인스타 릴스는 나중에: 같은 MP4를 공개 주소(예: Cloudflare R2)에 올리고 Graph API로 게시. API 게시는 바로 공개되니 승인 단계를 앞에 둬요.
