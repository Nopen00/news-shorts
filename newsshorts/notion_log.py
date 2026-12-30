"""노션 데이터베이스에 영상마다 한 줄(페이지)을 남긴다. NOTION_TOKEN, NOTION_DATABASE_ID 가 없으면 아무것도 안 함.

한 영상 = 한 줄. 제목은 유튜브 제목(예: 12월 30일 개발자 뉴스 EP.4).
① 영상 완성 때 줄을 만들고, ② 사용량과 ③ 리뷰는 그 줄 안에 문단으로 덧붙인다.
데이터베이스에 아래 이름의 열이 있으면 같이 채운다(없으면 건너뜀): 날짜(날짜), 편(선택), 링크(URL), 길이(숫자), 단계(선택).
표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

API = "https://api.notion.com/v1"
VERSION = "2022-06-28"


def _env() -> tuple[str, str] | None:
    tok, db = os.environ.get("NOTION_TOKEN", "").strip(), os.environ.get("NOTION_DATABASE_ID", "").strip()
    return (tok, db.replace("-", "")) if tok and db else None


def _call(method: str, path: str, body: dict | None = None) -> dict:
    tok, _ = _env()
    req = urllib.request.Request(f"{API}{path}", method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {tok}", "Notion-Version": VERSION,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


_DB: dict[str, str] = {}


def _db() -> str:
    """시크릿의 ID가 데이터베이스가 아니라 그 데이터베이스가 든 페이지여도 찾아 쓴다."""
    if "id" in _DB:
        return _DB["id"]
    _, raw = _env()
    try:
        _call("GET", f"/databases/{raw}")
        _DB["id"] = raw
        return raw
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    try:
        kids = _call("GET", f"/blocks/{raw}/children?page_size=100")["results"]
    except urllib.error.HTTPError as e:
        print(f"노션: 데이터베이스도 페이지도 못 찾았어요({e.code}). 노션에서 그 데이터베이스(또는 페이지) 오른쪽 위 ··· → 연결에 "
              "이 통합을 추가했는지, NOTION_DATABASE_ID가 맞는지 확인해 주세요")
        raise
    dbs = [b["id"] for b in kids if b.get("type") == "child_database"]
    if not dbs:
        raise KeyError("그 페이지 안에 데이터베이스가 없어요")
    print("노션: 받은 ID가 페이지라서, 그 안의 첫 데이터베이스에 기록해요")
    _DB["id"] = dbs[0].replace("-", "")
    return _DB["id"]


def _schema() -> tuple[str, dict]:
    db = _db()
    props = _call("GET", f"/databases/{db}")["properties"]
    title = next(n for n, p in props.items() if p["type"] == "title")
    return title, {n: p["type"] for n, p in props.items()}


def _paragraphs(text: str) -> list[dict]:
    out = []
    for line in text.splitlines() or [""]:
        for i in range(0, max(1, len(line)), 1900):
            out.append({"object": "block", "type": "paragraph",
                        "paragraph": {"rich_text": [{"type": "text", "text": {"content": line[i:i + 1900]}}]}})
    return out[:100]


def _set(props: dict, types: dict, name: str, value) -> None:
    t = types.get(name)
    if value is None or not t:
        return
    if t == "date":
        props[name] = {"date": {"start": value}}
    elif t == "select":
        props[name] = {"select": {"name": str(value)}}
    elif t == "url":
        props[name] = {"url": value}
    elif t == "number":
        props[name] = {"number": value}
    elif t == "rich_text":
        props[name] = {"rich_text": [{"type": "text", "text": {"content": str(value)[:1900]}}]}


def _find(title_prop: str, title: str) -> str | None:
    db = _db()
    res = _call("POST", f"/databases/{db}/query",
                {"filter": {"property": title_prop, "title": {"equals": title}}, "page_size": 1})["results"]
    return res[0]["id"] if res else None


def log(title: str, heading: str, text: str, *, date: str | None = None, edition: str | None = None,
        url: str | None = None, seconds: float | None = None, stage: str | None = None) -> bool:
    """제목이 같은 줄이 있으면 문단을 덧붙이고, 없으면 만든다. 실패해도 영상 작업은 멈추지 않는다."""
    if not _env():
        return False
    try:
        tp, types = _schema()
        props: dict = {}
        _set(props, types, "날짜", date)
        _set(props, types, "편", edition)
        _set(props, types, "링크", url)
        _set(props, types, "길이", seconds)
        _set(props, types, "단계", stage)
        blocks = _paragraphs(f"{heading}\n{text}")
        page = _find(tp, title)
        if page:
            if props:
                _call("PATCH", f"/pages/{page}", {"properties": props})
            _call("PATCH", f"/blocks/{page}/children", {"children": blocks})
        else:
            props[tp] = {"title": [{"type": "text", "text": {"content": title}}]}
            db = _db()
            _call("POST", "/pages", {"parent": {"database_id": db}, "properties": props, "children": blocks})
        print(f"노션 기록: {title} · {heading}")
        return True
    except (urllib.error.URLError, OSError, KeyError, StopIteration, ValueError) as e:
        print(f"노션 기록 실패: {type(e).__name__}: {getattr(e, 'code', '')}")   # 토큰은 찍지 않는다
        return False
