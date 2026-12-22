from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(BACKEND_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "GymFlow"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_DEBUG: bool = True
    APP_TIMEZONE: str = "Asia/Kolkata"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    PUBLIC_GYM_BASE_URL: str = "http://localhost:5173/gym"

    JWT_SECRET_KEY: str = "dev-insecure-secret-change-in-production-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    APP_ENCRYPTION_KEY: str = ""

    DATABASE_URL: str = "sqlite:///./gymflow_dev.db"

    SUPER_ADMIN_EMAIL: str = "admin@gymflow.in"
    SUPER_ADMIN_NAME: str = "GymFlow Owner"
    SUPER_ADMIN_PASSWORD: str = ""

    OTP_EXPIRE_MINUTES: int = 10
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_MAX_PER_HOUR: int = 5
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30

    EMAIL_PROVIDER: Literal["mock", "smtp", "resend"] = "mock"
    EMAIL_FROM: str = "GymFlow <noreply@gymflow.in>"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    RESEND_API_KEY: str = ""

    WHATSAPP_PROVIDER: Literal["mock", "cloud_api"] = "mock"
    WHATSAPP_API_VERSION: str = "v21.0"
    WHATSAPP_DEFAULT_PHONE_NUMBER_ID: str = ""
    WHATSAPP_DEFAULT_ACCESS_TOKEN: str = ""

    UPLOAD_DIR: str = str(BACKEND_ROOT / "uploads")
    MAX_LOGO_BYTES: int = 2 * 1024 * 1024
    MAX_BANNER_BYTES: int = 5 * 1024 * 1024

    @field_validator("APP_ENV", mode="before")
    @classmethod
    def lowercase_env(cls, value: str) -> str:
        return value.lower() if isinstance(value, str) else value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.BACKEND_CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    def validate_production_secrets(self) -> None:
        if not self.is_production:
            return
        if len(self.JWT_SECRET_KEY) < 32 or "CHANGE_ME" in self.JWT_SECRET_KEY or "dev-insecure" in self.JWT_SECRET_KEY:
            raise RuntimeError("JWT_SECRET_KEY must be a strong random secret (>=32 chars) in production.")
        if not self.APP_ENCRYPTION_KEY:
            raise RuntimeError("APP_ENCRYPTION_KEY must be set to a valid Fernet key in production.")
        if not self.COOKIE_SECURE:
            raise RuntimeError("COOKIE_SECURE must be true in production.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
