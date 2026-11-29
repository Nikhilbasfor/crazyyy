import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    APP_NAME: str = "RankAI"
    APP_TAGLINE: str = "AI Search Capture & GEO Execution Engine"

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    # Supports SQLite locally and Supabase PostgreSQL in production (zero code changes)
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'rankai.db').as_posix()}"
    ).strip()

    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin").strip()
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "rankai2026").strip()
    SESSION_SECRET: str = os.getenv(
        "SESSION_SECRET", "rankai-dev-secret-change-in-production"
    ).strip()


settings = Settings()
