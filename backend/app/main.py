from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import Base, engine, SessionLocal
from app.api.routes import router
from app.services.seed import seed_database

app = FastAPI(title=settings.PROJECT_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    from sqlalchemy import text
    with engine.connect() as conn:
        for col in ("rule_type", "target_category", "target_field"):
            try:
                conn.execute(text(f"ALTER TABLE policies ADD COLUMN {col} VARCHAR(64)"))
                conn.commit()
            except Exception:
                pass
        for col_sql in (
            "ALTER TABLE employees ADD COLUMN role VARCHAR(20) DEFAULT 'employee'",
            "ALTER TABLE employees ADD COLUMN password_hash VARCHAR(255)",
            "ALTER TABLE employees ADD COLUMN phone VARCHAR(32)",
            "ALTER TABLE employees ADD COLUMN account_status VARCHAR(20) DEFAULT 'APPROVED'",
            "ALTER TABLE employees ADD COLUMN registered_at DATETIME",
            "ALTER TABLE employees ADD COLUMN reviewed_by VARCHAR(120)",
            "ALTER TABLE employees ADD COLUMN reviewed_at DATETIME",
            "ALTER TABLE employees ADD COLUMN review_note TEXT",
            "ALTER TABLE employees ADD COLUMN last_login_at DATETIME",
            "ALTER TABLE employees ADD COLUMN profile_picture TEXT",
            "ALTER TABLE employees ADD COLUMN token_version INTEGER DEFAULT 1",
            "ALTER TABLE employees ADD COLUMN notify_email BOOLEAN DEFAULT 1",
            "ALTER TABLE employees ADD COLUMN notify_claim_submission BOOLEAN DEFAULT 1",
            "ALTER TABLE employees ADD COLUMN notify_claim_approval BOOLEAN DEFAULT 1",
            "ALTER TABLE employees ADD COLUMN notify_claim_rejection BOOLEAN DEFAULT 1",
            "ALTER TABLE employees ADD COLUMN notify_account_activity BOOLEAN DEFAULT 1",
            "ALTER TABLE employees ADD COLUMN notify_admin_announcements BOOLEAN DEFAULT 1",
        ):
            try:
                conn.execute(text(col_sql))
                conn.commit()
            except Exception:
                pass
        for col_sql in (
            "ALTER TABLE receipts ADD COLUMN detected_language VARCHAR(120)",
            "ALTER TABLE receipts ADD COLUMN language_status VARCHAR(40) DEFAULT 'PENDING'",
            "ALTER TABLE receipts ADD COLUMN original_text TEXT",
            "ALTER TABLE receipts ADD COLUMN translated_text TEXT",
            "ALTER TABLE expense_line_items ADD COLUMN original_amount FLOAT",
        ):
            try:
                conn.execute(text(col_sql))
                conn.commit()
            except Exception:
                pass
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
