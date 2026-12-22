import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")

class Settings:
    PROJECT_NAME: str = "ClaimNetra — AI-Powered Expense Claim Auditor"
    COMPANY_NAME: str = "Meridian Services Pvt Ltd"
    COMPANY_GSTIN: str = "36AAAAA0000A1Z5"
    COMPANY_HEAD_OFFICE: str = "Hyderabad"
    CURRENCY: str = "INR"

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    _raw_db_url: str = os.getenv("DATABASE_URL", "")
    DATABASE_URL: str = (
        f"sqlite:///{(BASE_DIR / _raw_db_url.replace('sqlite:///./', '')).as_posix()}"
        if _raw_db_url.startswith("sqlite:///./")
        else (_raw_db_url or f"sqlite:///{(BASE_DIR / 'claimnetra.db').as_posix()}")
    )
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,https://claim-netra.vercel.app,https://inducodes.tech",
        ).split(",")
        if origin.strip()
    ]

    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: set[str] = {".jpg", ".jpeg", ".png", ".pdf"}

settings = Settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
