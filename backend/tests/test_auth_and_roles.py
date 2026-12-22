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

    # Seed using a session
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


def test_unauthenticated_requests_are_rejected(client):
    assert client.get("/api/claims").status_code == 401
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/employee/summary").status_code == 401
    assert client.get("/api/employees").status_code == 401
    assert client.get("/api/reports/csv").status_code == 401


def test_invalid_credentials_rejected(client):
    res = _login(client, "emp001@example.com", "wrong-password")
    assert res.status_code == 401


def test_employee_login_redirects_and_scopes_access(client):
    res = _login(client, "emp001@example.com")
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["role"] == "employee"
    assert body["redirect_to"] == "/employee/dashboard"
    headers = {"Authorization": f"Bearer {body['access_token']}"}

    # Employee can access their own summary & claims
    assert client.get("/api/employee/summary", headers=headers).status_code == 200
    my_claims = client.get("/api/claims", headers=headers).json()
    assert all(c["employee_id"] == "E001" for c in my_claims)

    # Employee CANNOT access auditor endpoints
    assert client.get("/api/dashboard", headers=headers).status_code == 403
    assert client.get("/api/employees", headers=headers).status_code == 403
    assert client.get("/api/audit-results", headers=headers).status_code == 403
    assert client.get("/api/duplicates", headers=headers).status_code == 403
    assert client.get("/api/reports/csv", headers=headers).status_code == 403
    assert client.get("/api/reports/pdf", headers=headers).status_code == 403
    assert client.post("/api/claims/1/decision", json={"action": "APPROVED"}, headers=headers).status_code == 403
    assert client.post("/api/policies", json={
        "policy_code": "P99", "rule_key": "hack", "title": "Hack", "description": "x"
    }, headers=headers).status_code == 403


def test_employee_cannot_spoof_other_employee_on_create_claim(client):
    res = _login(client, "emp001@example.com")
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    created = client.post("/api/claims", json={
        "employee_id": "E002",
        "reference_id": "TR-101",
        "business_purpose": "Attempt spoof",
    }, headers=headers)
    assert created.status_code == 200
    assert created.json()["employee_id"] == "E001"


def test_employee_cannot_read_another_employees_claim(client):
    aud_res = _login(client, "emp029@example.com")
    aud_headers = {"Authorization": f"Bearer {aud_res.json()['access_token']}"}
    all_claims = client.get("/api/claims", headers=aud_headers).json()
    e002_claim = next(c for c in all_claims if c["employee_id"] == "E002")

    emp_res = _login(client, "emp001@example.com")
    emp_headers = {"Authorization": f"Bearer {emp_res.json()['access_token']}"}
    assert client.get(f"/api/claims/{e002_claim['id']}", headers=emp_headers).status_code == 403


def test_auditor_login_and_full_workflow(client):
    res = _login(client, "emp029@example.com")
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["role"] == "auditor"
    assert body["redirect_to"] == "/auditor/dashboard"
    headers = {"Authorization": f"Bearer {body['access_token']}"}

    # Auditor can see dashboard, all claims, employees, policies, reports
    dash = client.get("/api/dashboard", headers=headers)
    assert dash.status_code == 200
    assert "high_risk_claims" in dash.json()

    claims = client.get("/api/claims", headers=headers).json()
    assert len(claims) >= 2
    assert "risk_score" in claims[0] and "risk_level" in claims[0]

    assert client.get("/api/employees", headers=headers).status_code == 200
    assert client.get("/api/duplicates", headers=headers).status_code == 200
    assert client.get("/api/reports/csv", headers=headers).status_code == 200
    assert client.get("/api/reports/pdf", headers=headers).status_code == 200

    # Auditor can approve a claim
    claim_id = claims[0]["id"]
    dec = client.post(
        f"/api/claims/{claim_id}/decision",
        json={"action": "APPROVED", "comment": "Looks compliant"},
        headers=headers,
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "APPROVED"
