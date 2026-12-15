"""Pydantic schemas for Contract Management endpoints."""

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ContractStatus(str, Enum):
    """Lifecycle status of a contract."""

    DRAFT = "draft"
    ACTIVE = "active"
    EXPIRED = "expired"
    TERMINATED = "terminated"


class ContractBase(BaseModel):
    """Shared fields for contract creation and representation."""

    title: str = Field(..., min_length=1, max_length=200)
    counterparty: str = Field(..., min_length=1, max_length=150)
    value: float = Field(0.0, ge=0.0)
    status: ContractStatus = ContractStatus.DRAFT
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    notes: str = Field("", max_length=2000)


class ContractCreate(ContractBase):
    """Payload for creating a new contract."""


class ContractUpdate(BaseModel):
    """Payload for partially updating an existing contract."""

    title: Optional[str] = Field(None, min_length=1, max_length=200)
    counterparty: Optional[str] = Field(None, min_length=1, max_length=150)
    value: Optional[float] = Field(None, ge=0.0)
    status: Optional[ContractStatus] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=2000)


class ContractResponse(ContractBase):
    """Contract resource returned by the API."""

    id: int
    created_at: datetime
    updated_at: datetime
