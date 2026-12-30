"""리뷰용 장면 모음 사진. 0.5초에서 시작해 처음 3초는 1초마다, 그 뒤는 3초마다 장면을 뽑아 한 장에 모은다(약 22장).

    python scripts/review_frames.py 영상.mp4 모음.png [음성시간.json]

음성시간 json(main.py가 out/날짜/tts.json으로 남김)을 주면 장면마다 몇 번째 장인지도 적는다.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

COLS, TW, TH, LABEL = 6, 270, 480, 46


def duration(video: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(video)], capture_output=True, text=True, check=True)
    return float(out.stdout)


def times(total: float) -> list[float]:
    # 0초는 로딩·네트워크에 따라 시청자에게 안 보일 수 있어서 0.5초부터 찍는다
    ts = [0.5, 1.0, 2.0] + [float(t) for t in range(3, int(total) + 1, 3)]
    return [min(t, total - 0.1) for t in ts if t < total]


def font(size: int):
    for f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def scene_name(tts: dict | None, t: float) -> str:
    if not tts:
        return ""
    name = ""
    for s in tts["slides"]:
        if t >= s["start"]:
            name = s["name"]
    return name


def main(video: Path, out_png: Path, tts_json: Path | None = None) -> None:
    tts = json.loads(tts_json.read_text(encoding="utf-8")) if tts_json and tts_json.exists() else None
    ts = times(duration(video))
    rows = (len(ts) + COLS - 1) // COLS
    sheet = Image.new("RGB", (COLS * TW, rows * (TH + LABEL)), (20, 20, 20))
    draw, f = ImageDraw.Draw(sheet), font(24)
    with tempfile.TemporaryDirectory() as tmp:
        for k, t in enumerate(ts):
            png = Path(tmp) / f"f{k:02d}.png"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video),
                            "-frames:v", "1", "-vf", f"scale={TW}:{TH}", str(png)], check=True)
            x, y = (k % COLS) * TW, (k // COLS) * (TH + LABEL)
            sheet.paste(Image.open(png), (x, y + LABEL))
            label = f"{int(t // 60)}:{t % 60:04.1f}  {scene_name(tts, t)}"
            draw.text((x + 10, y + 9), label, fill=(198, 244, 50), font=f)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png, optimize=True)
    print(f"리뷰용 장면 모음: {out_png} ({len(ts)}장)")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
