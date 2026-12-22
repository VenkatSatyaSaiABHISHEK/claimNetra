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


def test_employee_profile_update_cannot_change_role_or_id(client):
    tok = _login(client, "emp001@example.com").json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    res = client.put("/api/auth/me", json={
        "name": "Aarav M. Updated",
        "phone": "+91 9988776655",
        "city": "Chennai",
    }, headers=h)
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "E001"
    assert data["role"] == "employee"
    assert data["name"] == "Aarav M. Updated"
    assert data["phone"] == "+91 9988776655"
    assert data["last_login_at"] is not None


def test_change_password_and_logout_all_revokes_old_token(client):
    tok1 = _login(client, "emp001@example.com").json()["access_token"]
    h1 = {"Authorization": f"Bearer {tok1}"}

    # Wrong current password rejected
    bad = client.post("/api/auth/change-password", json={
        "current_password": "wrong",
        "new_password": "newPassword9",
        "confirm_new_password": "newPassword9",
    }, headers=h1)
    assert bad.status_code == 400

    # Valid change succeeds and returns new token; old token is revoked
    ok = client.post("/api/auth/change-password", json={
        "current_password": DEFAULT_DEMO_PASSWORD,
        "new_password": "newPassword9",
        "confirm_new_password": "newPassword9",
    }, headers=h1)
    assert ok.status_code == 200
    tok2 = ok.json()["access_token"]
    assert client.get("/api/auth/me", headers=h1).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok2}"}).status_code == 200

    # Logout all revokes tok2 too
    assert client.post("/api/auth/logout-all", headers={"Authorization": f"Bearer {tok2}"}).status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok2}"}).status_code == 401


def test_notification_preferences_persist(client):
    tok = _login(client, "emp001@example.com").json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    upd = client.put("/api/settings/notifications", json={
        "notify_email": False,
        "notify_claim_submission": True,
        "notify_claim_approval": True,
        "notify_claim_rejection": False,
        "notify_account_activity": True,
        "notify_admin_announcements": False,
    }, headers=h)
    assert upd.status_code == 200

    fetched = client.get("/api/settings/notifications", headers=h).json()
    assert fetched["notify_email"] is False
    assert fetched["notify_claim_rejection"] is False
    assert fetched["notify_admin_announcements"] is False


def test_company_settings_admin_only(client):
    emp_tok = _login(client, "emp001@example.com").json()["access_token"]
    emp_h = {"Authorization": f"Bearer {emp_tok}"}
    assert client.get("/api/settings/company", headers=emp_h).status_code == 403
    assert client.put("/api/settings/company", json={"company_name": "Hacked"}, headers=emp_h).status_code == 403

    aud_tok = _login(client, "emp029@example.com").json()["access_token"]
    aud_h = {"Authorization": f"Bearer {aud_tok}"}
    get_res = client.get("/api/settings/company", headers=aud_h)
    assert get_res.status_code == 200
    assert get_res.json()["company_name"] == "Meridian Services Pvt Ltd"

    put_res = client.put("/api/settings/company", json={
        "company_name": "Meridian Services India Pvt Ltd",
        "company_contact_email": "audit@meridian.example.com",
        "company_head_office": "Hyderabad",
        "default_registration_approval": "PENDING",
        "currency": "INR",
    }, headers=aud_h)
    assert put_res.status_code == 200
    assert put_res.json()["company_name"] == "Meridian Services India Pvt Ltd"
