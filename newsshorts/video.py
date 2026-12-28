"""장별 그림과 음성을 이어 붙여 세로 MP4(H.264/AAC, 30fps)를 만든다.
유튜브 쇼츠와 인스타 릴스 규격(9:16, 1080x1920, AAC 48kHz)에 맞춘다."""
from __future__ import annotations

import os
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


def _duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def bgm_path() -> Path | None:
    """배경음악: 환경 변수 BGM_PATH, 없으면 assets/bgm.mp3. 둘 다 없으면 음악 없이."""
    p = os.environ.get("BGM_PATH", "").strip()
    cand = Path(p) if p else Path(__file__).resolve().parent.parent / "assets" / "bgm.mp3"
    return cand if cand.exists() else None


def join(segs: list[Path], out: Path, bgm: Path | None = None) -> float:
    """조각 MP4를 잇고, 배경음악이 있으면 작게 깔고 끝에서 줄인다."""
    lst = out.parent / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    joined = out.with_name(out.stem + "-voice.mp4") if bgm else out
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", "-movflags", "+faststart", str(joined)], check=True)
    total = _duration(joined)
    if bgm:
        vol = os.environ.get("BGM_VOLUME", "").strip() or "0.12"
        fade = max(0.0, total - 1.5)
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-stream_loop", "-1", "-i", str(bgm),
            "-filter_complex",
            f"[1:a]aresample=48000,volume={vol},afade=t=in:d=0.8,afade=t=out:st={fade:.2f}:d=1.5[b];"
            f"[0:a][b]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
            "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)], check=True)
        joined.unlink(missing_ok=True)
    return total
