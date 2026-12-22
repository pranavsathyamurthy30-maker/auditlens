"""Application settings loaded from environment variables or .env file."""

import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

# Load .env from backend/ or project root if present
load_dotenv()


class Settings:
    """Central configuration object used across the backend."""

    APP_NAME: str = "AuditLens API"
    VERSION: str = "1.0.0"

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./auditlens.db")

    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY", "dev-super-secret-change-me-in-production-9f8e7d6c"
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "120"))

    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", "./data/uploads"))
    CHROMA_DIR: Path = Path(os.getenv("CHROMA_DIR", "./data/chroma"))

    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    # Optional OpenAI integration; when empty, local fallback mode is active
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    @property
    def llm_enabled(self) -> bool:
        """Return True when an external LLM API key is configured."""
        return bool(self.OPENAI_API_KEY)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance and ensure data directories exist."""
    settings = Settings()
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    settings.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return settings
