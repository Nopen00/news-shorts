@echo off
chcp 65001 >nul
setlocal
rem 더블클릭하면 저장소를 최신으로 받고(git pull) 새 쇼츠 영상을 videos\날짜\ 로 내려받는다.
rem 이 파일은 scripts\windows 에 원본이 있고, save_videos.py 가 돌 때마다 videos\ 에 복사된다.

set "REPO="
if exist "%~dp0..\scripts\save_videos.py" set "REPO=%~dp0.."
if exist "%~dp0..\..\scripts\save_videos.py" set "REPO=%~dp0..\.."
if not defined REPO (
  echo news-shorts 저장소를 못 찾았어요. 이 파일을 저장소의 videos 폴더에 두고 실행해 주세요.
  goto :end
)
cd /d "%REPO%"

echo [1/2] 저장소를 최신으로 받는 중 (git pull)...
git pull --ff-only
if errorlevel 1 echo   git pull 이 안 됐어요. 위 메시지를 확인해 주세요. 영상 받기는 계속해요.

echo.
echo [2/2] 새 영상 내려받는 중...
set "PY=python"
where py >nul 2>nul && set "PY=py"
%PY% scripts\save_videos.py
if errorlevel 1 (
  echo.
  echo 영상 받기 중에 문제가 생겼어요. 위 메시지를 확인해 주세요.
) else (
  echo.
  echo 다 끝났어요. videos 폴더의 날짜 폴더를 열어 보세요.
)

:end
echo.
pause
