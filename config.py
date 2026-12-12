import os
from dataclasses import dataclass
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _resolve_db_path(raw_path: str) -> str:
    cleaned = (raw_path or "gym_tracker.db").strip()
    if os.path.isabs(cleaned):
        return cleaned
    return os.path.join(BASE_DIR, cleaned)


@dataclass
class Config:
    """Application and SQLite database configuration loaded from .env."""

    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    DATABASE_PATH: str = _resolve_db_path(os.getenv("DATABASE_PATH", "gym_tracker.db"))
    PORT: int = int(os.getenv("PORT", "5000"))
    FLASK_DEBUG: bool = os.getenv("FLASK_DEBUG", "0").lower() in ("1", "true", "yes")
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    TESTING: bool = False
