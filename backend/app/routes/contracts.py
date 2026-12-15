"""CRUD routes for contracts (starter in-memory store)."""

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas import ContractCreate, ContractResponse, ContractStatus, ContractUpdate

router = APIRouter(prefix="/api/contracts", tags=["contracts"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _initial_contracts() -> dict[int, ContractResponse]:
    now = _utc_now()
    return {
        1: ContractResponse(
            id=1,
            title="Master Services Agreement",
            counterparty="Acme Corp",
            value=45000.0,
            status=ContractStatus.ACTIVE,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            notes="Annual enterprise services contract.",
            created_at=now,
            updated_at=now,
        ),
        2: ContractResponse(
            id=2,
            title="Cloud Hosting NDA",
            counterparty="Northstar Systems",
            value=0.0,
            status=ContractStatus.DRAFT,
            start_date=date(2026, 2, 15),
            end_date=date(2028, 2, 14),
            notes="Pending legal sign-off.",
            created_at=now,
            updated_at=now,
        ),
    }


_contracts: dict[int, ContractResponse] = _initial_contracts()
_next_id: int = 3


def reset_store() -> None:
    """Reset the in-memory contract store to seed data (useful for tests)."""
    global _contracts, _next_id
    _contracts = _initial_contracts()
    _next_id = 3


def _get_or_404(contract_id: int) -> ContractResponse:
    contract = _contracts.get(contract_id)
    if contract is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract {contract_id} not found",
        )
    return contract


@router.get("", response_model=list[ContractResponse])
def list_contracts(
    status_filter: Optional[ContractStatus] = Query(None, alias="status"),
) -> list[ContractResponse]:
    """Return all contracts, optionally filtered by status."""
    items = list(_contracts.values())
    if status_filter is not None:
        items = [item for item in items if item.status == status_filter]
    return items


@router.get("/{contract_id}", response_model=ContractResponse)
def get_contract(contract_id: int) -> ContractResponse:
    """Return a single contract by ID."""
    return _get_or_404(contract_id)


@router.post("", response_model=ContractResponse, status_code=status.HTTP_201_CREATED)
def create_contract(payload: ContractCreate) -> ContractResponse:
    """Create a new contract."""
    global _next_id
    now = _utc_now()
    contract = ContractResponse(
        id=_next_id,
        **payload.model_dump(),
        created_at=now,
        updated_at=now,
    )
    _contracts[_next_id] = contract
    _next_id += 1
    return contract


@router.patch("/{contract_id}", response_model=ContractResponse)
def update_contract(contract_id: int, payload: ContractUpdate) -> ContractResponse:
    """Partially update an existing contract."""
    existing = _get_or_404(contract_id)
    updates = payload.model_dump(exclude_unset=True)
    updated = existing.model_copy(update={**updates, "updated_at": _utc_now()})
    _contracts[contract_id] = updated
    return updated


@router.delete("/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contract(contract_id: int) -> None:
    """Delete a contract by ID."""
    _get_or_404(contract_id)
    del _contracts[contract_id]
