import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.core.database import Base, get_db
from app.services.seed import seed_database, DEFAULT_DEMO_PASSWORD


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_db = TestingSession()
    seed_database(seed_db)
    seed_db.close()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str, password: str = DEFAULT_DEMO_PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def _create_claim_with_item(client: TestClient, headers: dict, total_amount: float):
    c = client.post("/api/claims", json={
        "reference_id": "TR-101",
        "business_purpose": "Client workshop dinner",
    }, headers=headers).json()
    item = client.post(f"/api/claims/{c['id']}/line-items", json={
        "vendor_name": "Paradise Restaurant",
        "invoice_number": f"PR-{c['id']}",
        "expense_date": "2026-12-18",
        "category": "Local Travel",
        "city": "Hyderabad",
        "total_amount": total_amount,
    }, headers=headers).json()
    return c["id"], item["id"]


def test_matching_original_and_claimed_amount_passes(client):
    emp_h = {"Authorization": f"Bearer {_login(client, 'emp001@example.com').json()['access_token']}"}
    cid, _ = _create_claim_with_item(client, emp_h, 2000.0)
    # Audit with 2000 original and 2000 claimed -> no amount mismatch
    res = client.post(f"/api/claims/{cid}/audit", headers=emp_h).json()
    assert not any("mismatch" in (r.get("explanation") or "").lower() for r in res["results"])
    hist = client.get(f"/api/claims/{cid}/history", headers=emp_h).json()
    assert hist["items"][0]["original_amount"] == 2000.0
    assert hist["items"][0]["current_amount"] == 2000.0
    assert hist["items"][0]["is_amount_mismatch"] is False


def test_amount_mismatch_2000_to_200_and_20000_flagged(client):
    emp_h = {"Authorization": f"Bearer {_login(client, 'emp001@example.com').json()['access_token']}"}
    cid, item_id = _create_claim_with_item(client, emp_h, 2000.0)

    # Modify ₹2,000 -> ₹200
    upd1 = client.put(f"/api/line-items/{item_id}", json={
        "vendor_name": "Paradise Restaurant",
        "invoice_number": f"PR-{cid}",
        "expense_date": "2026-12-18",
        "category": "Local Travel",
        "city": "Hyderabad",
        "total_amount": 200.0,
    }, headers=emp_h)
    assert upd1.status_code == 200
    audit1 = client.post(f"/api/claims/{cid}/audit", headers=emp_h).json()
    assert audit1["results"][0]["primary_status"] == "NEEDS INFO"
    assert "mismatch" in audit1["results"][0]["explanation"].lower()

    # Modify again ₹200 -> ₹20,000
    upd2 = client.put(f"/api/line-items/{item_id}", json={
        "vendor_name": "Paradise Restaurant",
        "invoice_number": f"PR-{cid}",
        "expense_date": "2026-12-18",
        "category": "Local Travel",
        "city": "Hyderabad",
        "total_amount": 20000.0,
    }, headers=emp_h)
    assert upd2.status_code == 200
    audit2 = client.post(f"/api/claims/{cid}/audit", headers=emp_h).json()
    assert audit2["results"][0]["primary_status"] == "NEEDS INFO"
    assert "20,000" in audit2["results"][0]["explanation"]

    # Verify original amount preserved and both modifications recorded
    hist = client.get(f"/api/claims/{cid}/history", headers=emp_h).json()
    assert hist["items"][0]["original_amount"] == 2000.0
    assert hist["items"][0]["current_amount"] == 20000.0
    assert hist["items"][0]["is_amount_mismatch"] is True
    total_changes = [c for c in hist["changes"] if c["field_name"] == "total_amount"]
    assert len(total_changes) == 2
    assert total_changes[0]["is_amount_mismatch"] is True


def test_unauthorized_modification_denied_and_logged(client):
    emp1_h = {"Authorization": f"Bearer {_login(client, 'emp001@example.com').json()['access_token']}"}
    emp2_h = {"Authorization": f"Bearer {_login(client, 'emp002@example.com').json()['access_token']}"}
    aud_h = {"Authorization": f"Bearer {_login(client, 'emp029@example.com').json()['access_token']}"}

    cid, item_id = _create_claim_with_item(client, emp1_h, 2000.0)

    # E002 attempts to modify E001's line item -> 403 and logged as DENIED
    blocked = client.put(f"/api/line-items/{item_id}", json={
        "category": "Local Travel",
        "total_amount": 5000.0,
    }, headers=emp2_h)
    assert blocked.status_code == 403

    # Auditor sees DENIED attempt in company-wide activity log
    denied_logs = client.get("/api/activity-logs?action_type=UNAUTHORIZED_MODIFICATION", headers=aud_h).json()
    assert len(denied_logs) == 1
    assert denied_logs[0]["user_id"] == "E002"
    assert denied_logs[0]["status"] == "DENIED"
    assert denied_logs[0]["claim_id"] == cid


def test_activity_log_scoping_and_logout_tracking(client):
    emp1_tok = _login(client, "emp001@example.com").json()["access_token"]
    emp1_h = {"Authorization": f"Bearer {emp1_tok}"}
    emp2_tok = _login(client, "emp002@example.com").json()["access_token"]
    emp2_h = {"Authorization": f"Bearer {emp2_tok}"}
    aud_h = {"Authorization": f"Bearer {_login(client, 'emp029@example.com').json()['access_token']}"}

    # E001 logs out
    assert client.post("/api/auth/logout", headers=emp1_h).status_code == 200

    # E002 only sees their own logs, never E001's
    e2_logs = client.get("/api/activity-logs", headers=emp2_h).json()
    assert len(e2_logs) > 0
    assert all(l["user_id"] == "E002" for l in e2_logs)

    # Auditor sees E001's login and logout records
    e1_logs = client.get("/api/activity-logs?employee_id=E001", headers=aud_h).json()
    actions = [l["action_type"] for l in e1_logs]
    assert "LOGIN" in actions and "LOGOUT" in actions
