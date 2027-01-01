"""GitHub Actions가 만든 쇼츠 영상을 내 PC에 날짜별로 내려받는다.

Actions 아티팩트는 14일 뒤 지워지므로, 남아 있는 동안 받아 둔다.
  python scripts/save_videos.py            # 아직 안 받은 영상만 받기
  python scripts/save_videos.py --dry-run  # 무엇을 받을지 목록만 보기

저장 위치: 저장소의 videos/ 폴더(.gitignore 에 있어서 git에는 안 들어감)
  videos/00_영상 받기.bat   ← 다음부터는 이걸 더블클릭(git pull + 이 스크립트). 돌 때마다 scripts/windows/ 원본으로 맞춘다
  videos/2026-12-29/shorts-2026-12-29.mp4
  videos/2026-12-29/shorts-2026-12-29-security.mp4   (보안 편이 있는 날)
  videos/2026-12-29/youtube-2026-12-29.txt           (유튜브 제목·설명)
  videos/2026-12-29/thumbnail-2026-12-29.png         (섬네일. 섬네일 기능이 생긴 2027-01-02 빌드부터)

같은 원고를 여러 번 다시 만든 경우, 성공한 실행 중 가장 최근 빌드만 남긴다.
나중에 더 새 빌드가 생기면 그걸로 바꿔 둔다.

필요한 것: GitHub CLI(gh)로 로그인돼 있거나, 환경 변수 GH_TOKEN / GITHUB_TOKEN.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import requests

API = "https://api.github.com"
DEFAULT_REPO = "Nopen00/news-shorts"
WORKFLOW_PATH = ".github/workflows/shorts.yml"
NAME_RE = re.compile(r"^shorts-(\d{4}-\d{2}-\d{2})(-[a-z0-9-]+)?\.mp4$")
MARK = ".saved.json"   # 날짜 폴더마다: {원고 이름: {artifact_id, created_at, run_id}}


def token() -> str:
    for k in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    try:
        out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("GitHub 로그인이 필요해요. `gh auth login` 을 하거나 GH_TOKEN 환경 변수를 넣어 주세요.")


class GitHub:
    def __init__(self, repo: str):
        self.repo = repo
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token()}",
                               "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28"})
        self._runs: dict[int, dict] = {}

    def get(self, path: str, **params):
        r = self.s.get(f"{API}/repos/{self.repo}/{path}", params=params, timeout=60)
        r.raise_for_status()
        return r.json()

    def artifacts(self) -> list[dict]:
        out, page = [], 1
        while True:
            data = self.get("actions/artifacts", per_page=100, page=page)
            out += data["artifacts"]
            if len(data["artifacts"]) < 100:
                return out
            page += 1

    def run(self, run_id: int) -> dict:
        if run_id not in self._runs:
            self._runs[run_id] = self.get(f"actions/runs/{run_id}")
        return self._runs[run_id]

    def download(self, artifact_id: int) -> bytes:
        # GitHub이 임시 저장소 주소로 넘겨 준다. requests는 다른 주소로 넘어갈 때 인증 헤더를 떼고 따라간다.
        r = self.s.get(f"{API}/repos/{self.repo}/actions/artifacts/{artifact_id}/zip", timeout=600)
        r.raise_for_status()
        return r.content


def shorts_in_zip(data: bytes) -> dict[str, dict[str, bytes]]:
    """zip 안의 영상·youtube.txt·섬네일을 원고 이름별로 돌려준다. 예: {'2026-12-29': {'mp4': ..., 'txt': ...}}"""
    found: dict[str, dict[str, bytes]] = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        for n in names:
            base = n.rsplit("/", 1)[-1]
            m = NAME_RE.match(base)
            if not m:
                continue                         # 예전 빌드의 segments/*.mp4 같은 조각은 건너뜀
            key = base[len("shorts-"):-len(".mp4")]
            parent = n.rsplit("/", 1)[0] if "/" in n else ""
            item = {"mp4": z.read(n)}
            txt = f"{parent}/youtube.txt" if parent else "youtube.txt"
            if txt in names:
                item["txt"] = z.read(txt)
            png = f"{parent}/thumbnail-{key}.png" if parent else f"thumbnail-{key}.png"
            if png in names:
                item["png"] = z.read(png)
            found[key] = item
    return found


def load_mark(folder: Path) -> dict:
    p = folder / MARK
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


LAUNCHER = Path(__file__).resolve().parent / "windows" / "00_영상 받기.bat"


def copy_launcher(dest: Path) -> None:
    """더블클릭용 실행 파일을 videos/ 에 둔다(videos/는 git에 안 들어가서, 돌 때마다 최신 원본으로 맞춘다)."""
    if not LAUNCHER.exists():
        return
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / LAUNCHER.name
    if not target.exists() or target.read_bytes() != LAUNCHER.read_bytes():
        shutil.copyfile(LAUNCHER, target)
        print(f"더블클릭 실행 파일을 놓았어요: {target}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--dest", type=Path, default=Path(__file__).resolve().parents[1] / "videos")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not a.dry_run:
        copy_launcher(a.dest)

    gh = GitHub(a.repo)
    arts = [x for x in gh.artifacts()
            if not x["expired"] and (x["name"] == "shorts" or x["name"].startswith("shorts-"))]
    # 쇼츠 워크플로의 성공한 실행만, 최신 빌드부터
    good = []
    for x in arts:
        run = gh.run(x["workflow_run"]["id"])
        if run.get("path") == WORKFLOW_PATH and run.get("conclusion") == "success":
            good.append(x)
    good.sort(key=lambda x: x["created_at"], reverse=True)
    print(f"남아 있는 쇼츠 빌드 {len(good)}개를 확인해요 → {a.dest}")

    seen_path = a.dest / ".seen.json"     # 이미 열어 본 빌드 번호. 다음 실행 때 같은 빌드를 또 받지 않게
    seen = set(json.loads(seen_path.read_text())) if seen_path.exists() else set()
    done: set[str] = set()     # 이번 실행에서 이미 최신 빌드로 처리한 원고 이름
    saved = skipped = 0
    for x in good:
        if x["id"] in seen:
            continue
        # 새 이름(shorts-2026-12-29_2026-12-29-security)이면 zip을 열기 전에 건너뛸 수 있는지 본다
        hinted = x["name"][len("shorts-"):].split("_") if x["name"].startswith("shorts-") else None
        if hinted and all(k in done for k in hinted):
            continue
        if hinted and all(load_mark(a.dest / k[:10]).get(k, {}).get("created_at", "") >= x["created_at"]
                          for k in hinted):
            done.update(hinted)
            skipped += len(hinted)
            continue
        if a.dry_run and not hinted:
            print(f"  받아서 확인할 예전 빌드: {x['id']} ({x['created_at']}, 이름에 날짜가 없음)")
            continue
        if a.dry_run and hinted:
            for k in hinted:
                if k not in done:
                    print(f"  받을 예정: {k} (빌드 {x['created_at']})")
                    done.add(k)
            continue

        try:
            items = shorts_in_zip(gh.download(x["id"]))
        except (requests.RequestException, zipfile.BadZipFile) as e:
            print(f"  ! 빌드 {x['id']} 내려받기 실패: {e}")
            continue
        if not a.dry_run:
            seen.add(x["id"])
            a.dest.mkdir(parents=True, exist_ok=True)
            seen_path.write_text(json.dumps(sorted(seen)))
        for key, item in items.items():
            if key in done:
                continue                          # 더 새 빌드로 이미 처리함
            done.add(key)
            folder = a.dest / key[:10]
            mark = load_mark(folder)
            if mark.get(key, {}).get("created_at", "") >= x["created_at"]:
                skipped += 1
                continue
            if a.dry_run:
                print(f"  받을 예정: {key} (빌드 {x['created_at']})")
                continue
            folder.mkdir(parents=True, exist_ok=True)
            tmp = folder / f"shorts-{key}.mp4.part"
            tmp.write_bytes(item["mp4"])
            shutil.move(tmp, folder / f"shorts-{key}.mp4")
            if "txt" in item:
                (folder / f"youtube-{key}.txt").write_bytes(item["txt"])
            if "png" in item:
                (folder / f"thumbnail-{key}.png").write_bytes(item["png"])
            mark[key] = {"artifact_id": x["id"], "created_at": x["created_at"], "run_id": x["workflow_run"]["id"]}
            (folder / MARK).write_text(json.dumps(mark, ensure_ascii=False, indent=2), encoding="utf-8")
            saved += 1
            print(f"  저장: {folder / f'shorts-{key}.mp4'} ({len(item['mp4']) / 1e6:.1f}MB)")

    print(f"끝: 새로 저장 {saved}개, 이미 있음 {skipped}개" + (" (목록만 봤어요)" if a.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
