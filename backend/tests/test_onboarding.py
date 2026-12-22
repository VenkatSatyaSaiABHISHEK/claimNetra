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


def _register_payload(emp_id="E031", email="newemp@example.com", password="securePassword1", confirm="securePassword1"):
    return {
        "full_name": "Priya Verma",
        "employee_id": emp_id,
        "email": email,
        "phone": "+91 9876543210",
        "department": "Engineering",
        "designation": "Consultant",
        "city": "Hyderabad",
        "password": password,
        "confirm_password": confirm,
    }


def _login(client: TestClient, email: str, password: str = DEFAULT_DEMO_PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_full_onboarding_approval_and_claim_flow(client):
    # 1. Register new employee
    reg = client.post("/api/auth/register", json=_register_payload())
    assert reg.status_code == 201
    emp = reg.json()["employee"]
    assert emp["role"] == "employee"
    assert emp["account_status"] == "PENDING"
    assert "password_hash" not in emp

    # 2. Duplicate ID and email blocked
    assert client.post("/api/auth/register", json=_register_payload(emp_id="E031", email="other@example.com")).status_code == 409
    assert client.post("/api/auth/register", json=_register_payload(emp_id="E032", email="newemp@example.com")).status_code == 409

    # 3. Pending employee cannot log in
    pending_login = _login(client, "newemp@example.com", "securePassword1")
    assert pending_login.status_code == 403
    assert "approval" in pending_login.json()["detail"].lower()

    # 4. Admin logs in, views pending, approves
    admin_tok = _login(client, "emp029@example.com").json()["access_token"]
    admin_h = {"Authorization": f"Bearer {admin_tok}"}
    pending_list = client.get("/api/employees?status=PENDING", headers=admin_h).json()
    assert any(e["id"] == "E031" for e in pending_list)

    approved = client.post("/api/employees/E031/review", json={"action": "APPROVE", "note": "Verified HR record"}, headers=admin_h)
    assert approved.status_code == 200
    assert approved.json()["account_status"] == "APPROVED"

    # 5. Approved employee logs in and submits a claim
    emp_login = _login(client, "newemp@example.com", "securePassword1")
    assert emp_login.status_code == 200
    assert emp_login.json()["redirect_to"] == "/employee/dashboard"
    emp_h = {"Authorization": f"Bearer {emp_login.json()['access_token']}"}

    claim = client.post("/api/claims", json={
        "reference_id": "TR-101",
        "business_purpose": "Onboarding trip",
    }, headers=emp_h)
    assert claim.status_code == 200
    assert claim.json()["employee_id"] == "E031"

    # 6. Employee cannot approve/edit/manage accounts
    assert client.post("/api/employees/E031/review", json={"action": "APPROVE"}, headers=emp_h).status_code == 403
    assert client.put("/api/employees/E031", json={"role": "auditor"}, headers=emp_h).status_code == 403
    assert client.get("/api/employees", headers=emp_h).status_code == 403

    # 7. Admin deactivates employee -> login blocked
    deact = client.post("/api/employees/E031/status", json={"account_status": "DEACTIVATED"}, headers=admin_h)
    assert deact.status_code == 200
    assert _login(client, "newemp@example.com", "securePassword1").status_code == 403

    # 8. Logs recorded
    logs = client.get("/api/employees/E031/logs", headers=admin_h).json()
    actions = [l["action"] for l in logs]
    assert "REGISTERED" in actions and "APPROVED" in actions and "DEACTIVATED" in actions


def test_rejected_account_cannot_login(client):
    client.post("/api/auth/register", json=_register_payload(emp_id="E033", email="rej@example.com"))
    admin_tok = _login(client, "emp029@example.com").json()["access_token"]
    admin_h = {"Authorization": f"Bearer {admin_tok}"}

    rej = client.post("/api/employees/E033/review", json={"action": "REJECT", "note": "Invalid ID"}, headers=admin_h)
    assert rej.status_code == 200
    assert rej.json()["account_status"] == "REJECTED"

    login_res = _login(client, "rej@example.com", "securePassword1")
    assert login_res.status_code == 403
    assert "rejected" in login_res.json()["detail"].lower()


def test_password_mismatch_rejected(client):
    res = client.post("/api/auth/register", json=_register_payload(emp_id="E034", email="mm@example.com", confirm="different"))
    assert res.status_code == 400


def test_admin_registration_follows_approval_workflow(client):
    admin_tok = _login(client, "emp029@example.com").json()["access_token"]
    admin_h = {"Authorization": f"Bearer {admin_tok}"}
    emp_tok = _login(client, "emp001@example.com").json()["access_token"]
    emp_h = {"Authorization": f"Bearer {emp_tok}"}

    # Employee cannot access admin registration endpoint
    assert client.post("/api/employees", json=_register_payload(emp_id="E035", email="blocked@example.com"), headers=emp_h).status_code == 403

    # Admin creates new employee -> starts PENDING
    created = client.post("/api/employees", json=_register_payload(emp_id="E035", email="adminnew@example.com"), headers=admin_h)
    assert created.status_code == 201
    assert created.json()["employee"]["account_status"] == "PENDING"
    assert created.json()["employee"]["role"] == "employee"

    # Duplicate blocked
    assert client.post("/api/employees", json=_register_payload(emp_id="E035", email="dup@example.com"), headers=admin_h).status_code == 409

    # Cannot log in while PENDING
    assert _login(client, "adminnew@example.com", "securePassword1").status_code == 403

    # Admin approves -> employee can log in
    assert client.post("/api/employees/E035/review", json={"action": "APPROVE"}, headers=admin_h).status_code == 200
    assert _login(client, "adminnew@example.com", "securePassword1").status_code == 200
