"""Basic integration tests for the Contract Management FastAPI backend."""

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.routes.contracts import reset_store

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_contracts():
    reset_store()


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_seed_contracts():
    response = client.get("/api/contracts")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2


def test_create_update_delete_contract():
    created = client.post(
        "/api/contracts",
        json={
            "title": "Vendor Support SLA",
            "counterparty": "Initech",
            "value": 12000,
            "status": "draft",
        },
    )
    assert created.status_code == 201
    contract_id = created.json()["id"]

    updated = client.patch(
        f"/api/contracts/{contract_id}",
        json={"status": "active"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "active"

    deleted = client.delete(f"/api/contracts/{contract_id}")
    assert deleted.status_code == 204

    missing = client.get(f"/api/contracts/{contract_id}")
    assert missing.status_code == 404
