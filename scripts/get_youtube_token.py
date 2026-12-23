"""내 PC에서 한 번만 실행해서 유튜브 업로드용 refresh token 을 받는다.

1) Google Cloud 콘솔에서 YouTube Data API v3 를 켜고, OAuth 클라이언트(데스크톱 앱)를 만든 뒤
   client_secret.json 을 이 파일 옆에 내려받는다.
2) pip install google-auth-oauthlib
3) python scripts/get_youtube_token.py  → 브라우저에서 내 유튜브 계정으로 허용
4) 출력된 세 값을 GitHub 저장소 Settings > Secrets and variables > Actions 에 넣는다.
   토큰은 비밀번호처럼 다루고, 채팅이나 코드에 붙여 넣지 않는다.
"""
from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json", scopes=["https://www.googleapis.com/auth/youtube.upload"])
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("YT_CLIENT_ID =", creds.client_id)
print("YT_CLIENT_SECRET =", creds.client_secret)
print("YT_REFRESH_TOKEN =", creds.refresh_token)
