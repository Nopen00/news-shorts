"""원고의 각 장을 1080x1920 PNG로 만든다.

기본은 HTML/CSS 템플릿을 Playwright(Chromium)로 캡처한다. 글자가 상자를 넘치면 오류로 멈춘다.
Chromium이 없는 곳에서 흐름만 시험할 때는 engine="pil" 로 간단한 그림을 만든다.
"""
from __future__ import annotations

import base64
import json
import math
import os
import re
import subprocess
from datetime import date
from html import escape
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .schema import Short

W, H = 1080, 1920
BRAND = "개발자 뉴스 1분 요약"
TEMPLATES = Path(__file__).parent / "templates"
ASSETS = Path(__file__).resolve().parent.parent / "assets"


def _date_label(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.year}년 {d.month}월 {d.day}일"


def render_html(short: Short, out_dir: Path) -> list[Path]:
    from playwright.sync_api import sync_playwright

    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))
    tpl = env.get_template("card.html.j2")
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for i, slide in enumerate(short.slides):
            html = tpl.render(slide=slide, index=i, total=len(short.slides),
                              date_label=_date_label(short.date), brand=BRAND)
            page.set_content(html, wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            _check_captions(page, i, slide, cks, how)
            overflow = page.evaluate("(() => { const b = document.getElementById('box'); return b.scrollHeight > b.clientHeight; })()")
            if overflow:
                raise ValueError(f"{i + 1}번째 장의 글자가 화면을 넘쳐요: {slide.title}")
            path = out_dir / f"slide{i:02d}.png"
            page.screenshot(path=str(path), full_page=False)
            paths.append(path)
        browser.close()
    return paths


def render_pil(short: Short, out_dir: Path, font_path: str) -> list[Path]:
    """Chromium 없이 흐름을 시험하는 용도. 실제 영상은 render_html 을 쓴다."""
    from PIL import Image, ImageDraw, ImageFont

    def font(size: int):
        return ImageFont.truetype(font_path, size)

    def wrap(draw, text, f, maxw):
        lines, cur = [], ""
        for w in text.split(" "):
            t = f"{cur} {w}" if cur else w
            if draw.textlength(t, font=f) <= maxw:
                cur = t
                continue
            if cur:
                lines.append(cur)
            cur = w
        if cur:
            lines.append(cur)
        return lines

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    n = len(short.slides)
    for i, s in enumerate(short.slides):
        im = Image.new("RGB", (W, H), (14, 21, 28))
        d = ImageDraw.Draw(im)
        d.text((88, 150), _date_label(short.date), font=font(40), fill=(143, 161, 179))
        d.text((88, 206), BRAND, font=font(52), fill=(242, 246, 250))
        y = 560
        if s.tag:
            d.text((88, y), s.tag, font=font(44), fill=(111, 177, 255))
            y += 110
        for line in wrap(d, s.title, font(84), W - 176):
            d.text((88, y), line, font=font(84), fill=(255, 255, 255))
            y += 108
        y += 50
        for b in s.body:
            d.ellipse((92, y + 28, 112, y + 48), fill=(111, 177, 255))
            for line in wrap(d, b, font(54), W - 230):
                d.text((140, y), line, font=font(54), fill=(201, 212, 223))
                y += 77
            y += 26
        if s.source_name:
            d.text((88, 1630), f"출처: {s.source_name}", font=font(40), fill=(143, 161, 179))
        seg = (W - 176 - 16 * (n - 1)) / n
        for k in range(n):
            x0 = 88 + k * (seg + 16)
            d.rounded_rectangle((x0, 1756, x0 + seg, 1770), radius=7,
                                fill=(111, 177, 255) if k <= i else (39, 51, 63))
        p = out_dir / f"slide{i:02d}.png"
        im.save(p)
        paths.append(p)
    return paths


# ---------------------------------------------------------------------------
# 움직이는 릴스 화면 (style=reel)
# ---------------------------------------------------------------------------

def _title_html(slide) -> str:
    """제목에서 강조할 말(slide.highlight)을 강조색으로. 없으면 hook 은 마지막 두 어절을 강조."""
    t = slide.title
    hl = slide.highlight
    if not hl and slide.kind == "hook":
        words = t.split()
        hl = " ".join(words[-2:]) if len(words) > 2 else None
    if hl and hl in t:
        a, b = t.split(hl, 1)
        return f"{escape(a)}<span class=\"hl\">{escape(hl)}</span>{escape(b)}"
    return escape(t)


def _info(short: Short, slide) -> str:
    if slide.kind == "item" and slide.source_name:
        return f"출처: {slide.source_name} · 원문을 읽고 내 말로 요약"
    if slide.kind == "outro":
        return f"{BRAND} · 매일 저녁"
    return f"{_date_label(short.date)} 기준 · 화면은 설명 그림"


def _check_captions(page, i: int, slide, cks: list[dict], how: str) -> None:
    """이 장의 스크립트가 돌고, 자막 줄마다 이 장 대본의 말이 뜨는지 확인한다. 아니면 멈춘다."""
    if page.evaluate("window.__slideNo") != i:
        raise RuntimeError(f"{i + 1}번째 장 화면 스크립트가 안 돌았어요")
    say_words = slide.say.split()
    shown = []
    for c in cks:
        mid = (c["s"] + c["e"]) / 2
        page.evaluate(f"setT({mid:.3f})")
        text = page.evaluate("document.getElementById('sub').innerText").split()
        now = page.evaluate("[...document.querySelectorAll('#sub span.now')].map(e => e.innerText)")
        want = [w["w"] for w in c["words"]]
        if text != want:
            raise RuntimeError(f"{i + 1}번째 장 자막이 대본과 달라요: {text} / {want}")
        if not now or now[0] not in say_words:
            raise RuntimeError(f"{i + 1}번째 장 {mid:.1f}초에 칠해진 단어가 없어요")
        shown.append(" ".join(text))
    print(f"자막 확인 {i + 1}번째 장({how}, {len(cks)}줄): {shown[0]} … {shown[-1]}")


def _item_index(short: Short, i: int) -> int:
    """i번째 장이 몇 번째 뉴스인지(0부터). hook은 -1(아무 칸도 안 켜짐), outro는 마지막 뉴스 번호(모두 켜짐)."""
    items = [k for k, s in enumerate(short.slides) if s.kind == "item"]
    if i in items:
        return items.index(i)
    return -1 if short.slides[i].kind in ("hook", "notice") else len(items) - 1


def _data_uri(f: Path) -> str:
    mime = {"png": "image/png", "webp": "image/webp", "svg": "image/svg+xml"}[f.suffix[1:]]
    return f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode()


def mascot_choice(slide) -> tuple[str, str]:
    """(색, 자세). 국내 소식은 초록(green), 해외 소식은 파랑(blue). hook·outro는 진행자인 초록.
    region이 비어 있으면 tag가 '해외'면 파랑, 그 밖은 초록. 자세가 비어 있으면 hook은 가리키기, 보안은 놀람, 나머지는 기본."""
    if slide.kind in ("hook", "notice", "outro"):
        color = "green"
    elif slide.region:
        color = "green" if slide.region == "국내" else "blue"
    else:
        color = "blue" if slide.tag == "해외" else "green"
    pose = slide.pose or ("point" if slide.kind == "hook" else "surprise" if slide.tag == "보안" else "basic")
    return color, pose


def _mascot_src(slide=None) -> str | None:
    if slide is not None:
        color, pose = mascot_choice(slide)
        for name in (f"{color}-{pose}.png", f"{color}-basic.png", f"{color}-{pose}.svg", f"{color}-basic.svg"):
            f = ASSETS / "mascots" / name
            if f.exists():
                return _data_uri(f)
    for name in ("mascot.png", "mascot.webp", "mascot.svg"):
        f = ASSETS / name
        if f.exists():
            return _data_uri(f)
    return None


def render_thumbnail(short: Short, out: Path) -> Path:
    """섬네일 한 장: 영상 첫 장과 같은 디자인에 날짜와 '개발자 뉴스'/'개발자 보안 뉴스'를 크게 넣는다."""
    from playwright.sync_api import sync_playwright

    security = short.edition == "security"
    d = date.fromisoformat(short.date)
    kind = '개발자<br><span class="hl">보안 뉴스</span>' if security else '<span class="hl">개발자 뉴스</span>'
    slide = short.slides[0].model_copy(update={"pose": "surprise" if security else "point"})
    items = [s for s in short.slides if s.kind == "item"]
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))
    html = env.get_template("reel.html.j2").render(
        slide=slide, slide_no=0, index=-1, total=len(items), chapters=items, date_label=_date_label(short.date), brand=BRAND,
        title_html=f"{d.month}월 {d.day}일<br>{kind}", info="", mascot_src=_mascot_src(slide), duration=0, chunks_json="[]", thumb=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        page.set_content(html, wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.evaluate("setT(99)")                       # 등장 효과가 다 끝난 화면
        if page.evaluate("(() => { const b = document.getElementById('box'); return b.scrollHeight > b.clientHeight; })()"):
            raise ValueError("섬네일 글자가 화면을 넘쳐요")
        page.screenshot(path=str(out))
        browser.close()
    return out


def render_motion(short: Short, voices: list[tuple[Path, float]], out_dir: Path, gap: float) -> list[Path]:
    """장마다 움직이는 화면을 프레임으로 찍어 음성과 합친 MP4 조각을 만든다.

    템플릿의 setT(t)가 t초의 화면 상태를 정하므로, 프레임마다 setT를 부르고 찍는다.
    """
    from playwright.sync_api import sync_playwright

    from .timing import chunks, word_times, word_times_from_marks
    from .tts import marks_path

    fps = int(os.environ.get("MOTION_FPS", "").strip() or "30")
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))
    tpl = env.get_template("reel.html.j2")
    out_dir.mkdir(parents=True, exist_ok=True)
    seg_dir = out_dir.parent / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    segs: list[Path] = []
    items = [s for s in short.slides if s.kind == "item"]
    chapters = [s.chapter or s.highlight or s.tag or f"{k + 1}번" for k, s in enumerate(items)]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for i, (slide, (voice, dur)) in enumerate(zip(short.slides, voices, strict=True)):
            seg_dur = dur + gap
            mp = marks_path(voice)
            if mp.exists():
                words, how = word_times_from_marks(slide.say, json.loads(mp.read_text()), dur), "음성 시각"
            else:
                words, how = word_times(slide.say, dur), "글자 수 어림"
            cks = chunks(words)
            # 장마다 새 페이지. 같은 페이지에 다시 그리면 앞 장의 스크립트(const)가 남아 자막이 첫 장에 멈춘다.
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            html = tpl.render(slide=slide, slide_no=i, index=_item_index(short, i), total=len(items), chapters=chapters,
                              date_label=_date_label(short.date),
                              brand=BRAND, title_html=_title_html(slide), info=_info(short, slide),
                              mascot_src=_mascot_src(slide), duration=round(dur, 3),
                              chunks_json=json.dumps(cks, ensure_ascii=False).replace("</", "<\\/"))
            page.set_content(html, wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            _check_captions(page, i, slide, cks, how)
            page.evaluate(f"setT({seg_dur})")
            overflow = page.evaluate("(() => { const b = document.getElementById('box'); return b.scrollHeight > b.clientHeight; })()")
            if overflow:
                raise ValueError(f"{i + 1}번째 장의 글자가 화면을 넘쳐요: {slide.title}")
            page.screenshot(path=str(out_dir / f"slide{i:02d}.png"))   # 카드뉴스·표지용 마지막 화면
            seg = seg_dir / f"seg{i:02d}.mp4"
            ff = subprocess.Popen([
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                "-i", str(voice),
                "-filter_complex", "[1:a]aresample=48000,apad[a]",
                "-map", "0:v", "-map", "[a]", "-t", f"{seg_dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-r", str(fps), "-g", str(fps * 2), "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                str(seg)], stdin=subprocess.PIPE)
            assert ff.stdin is not None
            for f in range(math.ceil(seg_dur * fps)):
                page.evaluate(f"setT({f / fps:.4f})")
                ff.stdin.write(page.screenshot(type="jpeg", quality=90))
            ff.stdin.close()
            if ff.wait() != 0:
                raise RuntimeError(f"{i + 1}번째 장 영상 만들기 실패")
            page.close()
            segs.append(seg)
        browser.close()
    return segs
