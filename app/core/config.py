import os
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "Relay")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    APIFY_API_TOKEN: str = os.getenv("APIFY_API_TOKEN", "").strip()
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./relay_local.db").strip()

    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin").strip()
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "rankai2026").strip()
    SESSION_SECRET: str = os.getenv("SESSION_SECRET", "relay-prod-secret-key-change-me").strip()

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        if url.startswith("postgresql://"):
            try:
                import psycopg  # noqa: F401
                return url.replace("postgresql://", "postgresql+psycopg://", 1)
            except ImportError:
                try:
                    import psycopg2  # noqa: F401
                    return url.replace("postgresql://", "postgresql+psycopg2://", 1)
                except ImportError:
                    return url
        return url


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
