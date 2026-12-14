"""Request and response shapes. Pydantic validates every input before it reaches the DB."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

MAX_AMOUNT_RUPEES = Decimal("10000000")  # 1 crore per expense is plenty for a trip


def _clean(text: str) -> str:
    return " ".join(text.split())


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    members: list[str] = Field(min_length=1, max_length=50)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = _clean(v)
        if not v:
            raise ValueError("group name is empty")
        return v

    @field_validator("members")
    @classmethod
    def clean_members(cls, v: list[str]) -> list[str]:
        seen: list[str] = []
        for raw in v:
            name = _clean(raw)[:40]
            if name and name.lower() not in {s.lower() for s in seen}:
                seen.append(name)
        if not seen:
            raise ValueError("add at least one member")
        return seen


class MemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    upi_id: str | None = Field(default=None, max_length=80)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = _clean(v)
        if not v:
            raise ValueError("name is empty")
        return v


class MemberUpdate(BaseModel):
    upi_id: str | None = Field(default=None, max_length=80)


class ExpenseCreate(BaseModel):
    description: str = Field(min_length=1, max_length=120)
    amount: Decimal = Field(gt=0, le=MAX_AMOUNT_RUPEES, decimal_places=2)
    paid_by: int
    split_between: list[int] = Field(min_length=1)

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str) -> str:
        v = _clean(v)
        if not v:
            raise ValueError("description is empty")
        return v


class SettlementCreate(BaseModel):
    from_member: int
    to_member: int
    amount: Decimal = Field(gt=0, le=MAX_AMOUNT_RUPEES, decimal_places=2)


class FeedbackCreate(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    rating: int | None = Field(default=None, ge=1, le=5)
    group_id: str | None = Field(default=None, max_length=32)
    page: str | None = Field(default=None, max_length=200)


class MemberOut(BaseModel):
    id: int
    name: str
    upi_id: str | None


class ExpenseOut(BaseModel):
    id: int
    description: str
    amount_paise: int
    paid_by: int
    shares: dict[int, int]
    created_at: datetime


class SettlementOut(BaseModel):
    id: int
    from_member: int
    to_member: int
    amount_paise: int
    created_at: datetime


class TransferOut(BaseModel):
    from_member: int
    to_member: int
    amount_paise: int


class GroupOut(BaseModel):
    id: str
    name: str
    currency: str
    created_at: datetime
    members: list[MemberOut]
    expenses: list[ExpenseOut]
    settlements: list[SettlementOut]
    balances: dict[int, int]
    settle_up: list[TransferOut]
    total_spent_paise: int


class FeedbackOut(BaseModel):
    id: int
    group_id: str | None
    rating: int | None
    message: str
    page: str | None
    app_version: str | None
    created_at: datetime
