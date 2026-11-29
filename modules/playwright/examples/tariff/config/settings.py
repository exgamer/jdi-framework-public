"""All settings of the run — from the environment and `.env` (`.env.example` lists the keys)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    base_url: str = os.environ.get("BASE_URL", "")
    admin_email: str = os.environ.get("ADMIN_EMAIL", "")
    admin_password: str = os.environ.get("ADMIN_PASSWORD", "")
    default_timeout_ms: int = int(os.environ.get("DEFAULT_TIMEOUT_MS", "10000"))


settings = Settings()
