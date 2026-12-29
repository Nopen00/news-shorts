"""쇼츠 원고(JSON) 형식. 저녁 브리핑 예약 작업이 이 형식으로 shorts/YYYY-MM-DD.json 을 만든다."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator

Tag = Literal["AI", "보안", "릴리스", "국내", "해외"]
Region = Literal["국내", "해외"]
Pose = Literal["basic", "point", "surprise"]


class Slide(BaseModel):
    kind: Literal["hook", "notice", "item", "outro"]  # notice: 보안 편 안내(인트로 바로 다음 장)
    tag: Tag | None = None
    title: str = Field(min_length=2, max_length=40)
    body: list[str] = Field(default_factory=list, max_length=5, description="item은 3줄까지, hook은 뉴스 개수만큼(5개까지)")
    say: str = Field(min_length=5, max_length=200, description="TTS가 읽을 문장. 숫자는 읽는 대로(5점6).")
    region: Region | None = Field(default=None, description="국내 소식이면 초록 도마뱀, 해외 소식이면 파란 도마뱀이 나온다")
    pose: Pose | None = Field(default=None, description="basic 기본, point 가리키기(핵심 숫자·제목), surprise 놀람(보안 사고·큰 발표)")
    chapter: str | None = Field(default=None, max_length=8, description="위쪽 챕터 줄에 뜨는 짧은 이름(예: CU스쿨). 비면 highlight를 쓴다")
    highlight: str | None = Field(default=None, max_length=20, description="제목에서 강조색으로 칠할 말(제목 안에 있어야 함)")
    source_name: str | None = None
    source_url: HttpUrl | None = None

    @field_validator("body")
    @classmethod
    def short_lines(cls, v: list[str]) -> list[str]:
        for line in v:
            if len(line) > 40:
                raise ValueError(f"화면 문장이 40자를 넘어요: {line!r}")
        return v


class Short(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    title: str = Field(max_length=90, description="그날 핵심 한 줄(기록용). 유튜브 제목은 upload.py가 '12월 29일 개발자 뉴스 EP.2' 꼴로 만든다.")
    caption: str = Field(max_length=300, description="설명란 첫 줄(더보기 전에 보이는 부분).")
    cta: str | None = Field(default=None, max_length=80, description="설명란 둘째 줄. 예: 저장해 두고 개발하는 친구한테 공유해 주세요.")
    note: str | None = Field(default=None, max_length=160, description="설명란 ※ 주의 한 줄. 예: 버전과 날짜는 원문 기준이에요.")
    edition: Literal["main", "security"] = Field(default="main", description="main 본편, security 보안 편(파일 이름 YYYY-MM-DD-security.json)")
    security_split: int | None = Field(default=None, ge=3, description="본편에만: 보안 소식 N개를 보안 편으로 따로 뺐으면 그 개수. 이때 본편 인트로나 마지막 장 say에 안내가 꼭 들어가야 한다")
    tags: list[str] = Field(default_factory=list, max_length=15)
    slides: list[Slide] = Field(min_length=3, max_length=8)  # hook + (notice) + 뉴스 5개 + outro

    @field_validator("slides")
    @classmethod
    def shape(cls, v: list[Slide]) -> list[Slide]:
        if v[0].kind != "hook":
            raise ValueError("첫 장은 hook 이어야 해요")
        if v[-1].kind != "outro":
            raise ValueError("마지막 장은 outro 여야 해요")
        for s in v:
            if s.kind == "item" and len(s.body) > 3:
                raise ValueError(f"뉴스 장의 본문은 3줄까지예요: {s.title}")
            if s.kind == "item" and not (s.source_name and s.source_url):
                raise ValueError(f"출처가 없는 항목이 있어요: {s.title}")
        return v
