"""장별 그림과 음성을 이어 붙여 세로 MP4(H.264/AAC, 30fps)를 만든다.
유튜브 쇼츠와 인스타 릴스 규격(9:16, 1080x1920, AAC 48kHz)에 맞춘다."""
from __future__ import annotations

import subprocess
from pathlib import Path

GAP = 0.35  # 장 사이 쉬는 시간(초)


def build(images: list[Path], voices: list[tuple[Path, float]], out: Path) -> float:
    work = out.parent / "segments"
    work.mkdir(parents=True, exist_ok=True)
    segs, total = [], 0.0
    for i, (img, (voice, dur)) in enumerate(zip(images, voices, strict=True)):
        seg_dur = dur + GAP
        seg = work / f"seg{i:02d}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-framerate", "30", "-i", str(img),
            "-i", str(voice),
            "-filter_complex", "[1:a]aresample=48000,apad[a]",
            "-map", "0:v", "-map", "[a]", "-t", f"{seg_dur:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-r", "30", "-g", "60", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            str(seg)], check=True)
        segs.append(seg)
        total += seg_dur
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    return total
