from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Status = Literal["open", "in_review", "closed"]


def _clean(values: list[str]) -> list[str]:
    cleaned = [v.strip() for v in values if v and v.strip()]
    if any(len(v) > 64 for v in cleaned):
        raise ValueError("identifiers must be at most 64 characters")
    return list(dict.fromkeys(cleaned))


class InvestigationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    account_ids: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("title must not be blank")
        return v

    @field_validator("account_ids")
    @classmethod
    def _ids(cls, v: list[str]) -> list[str]:
        return _clean(v)


class InvestigationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    status: Status | None = None


class AccountRef(BaseModel):
    account_id: str = Field(min_length=1, max_length=64)


class NoteCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("body")
    @classmethod
    def _body(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("note must not be blank")
        return v


class EvidenceCreate(BaseModel):
    kind: Literal["transaction", "path"]
    transaction_ids: list[str] = Field(min_length=1, max_length=12)
    note: str = Field(default="", max_length=2000)

    @field_validator("transaction_ids")
    @classmethod
    def _ids(cls, v: list[str]) -> list[str]:
        cleaned = _clean(v)
        if not cleaned:
            raise ValueError("at least one transaction id is required")
        return cleaned


class NoteOut(BaseModel):
    id: int
    body: str
    created_at: str


class EvidenceOut(BaseModel):
    evidence_id: str
    kind: str
    transaction_ids: list[str]
    note: str
    added_at: str


class InvestigationOut(BaseModel):
    id: str
    title: str
    description: str
    status: Status
    data_source: str
    created_at: str
    updated_at: str
    account_ids: list[str]
    notes: list[NoteOut]
    evidence: list[EvidenceOut]


class InvestigationList(BaseModel):
    items: list[InvestigationOut]
    total: int
    page: int
    page_size: int
