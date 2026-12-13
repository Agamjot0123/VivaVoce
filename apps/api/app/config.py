from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[1]          # apps/api
REPO_ROOT = API_ROOT.parents[1]                          # project root
DEFAULT_SECRET = "change-me-32-chars-minimum-xxxxxxxx"


def async_db_url(url: str) -> str:
    """Accept the postgres:// URLs that Neon/Supabase/Render hand out: use the asyncpg driver and translate libpq's
    sslmode (asyncpg calls it ssl); drop channel_binding, which asyncpg doesn't take."""
    parts = urlsplit(url)
    if parts.scheme not in ("postgres", "postgresql", "postgresql+asyncpg"):
        return url
    q = [("ssl" if k == "sslmode" else k, v) for k, v in parse_qsl(parts.query) if k != "channel_binding"]
    return urlunsplit(parts._replace(scheme="postgresql+asyncpg", query=urlencode(q)))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(str(REPO_ROOT / ".env"), ".env"), extra="ignore")

    app_name: str = "VivaVoce"
    env: Literal["dev", "demo", "prod", "test"] = "dev"
    # D01: SQLite locally, Postgres (postgresql+asyncpg://...) in Docker/prod
    database_url: str = f"sqlite+aiosqlite:///{API_ROOT / 'data' / 'vivavoce.db'}"
    # D03/D04: empty = in-process jobs + in-memory pub/sub
    redis_url: str = ""
    jobs_mode: Literal["inline", "background", "arq"] = "background"
    jwt_secret: str = DEFAULT_SECRET
    jwt_ttl_hours: int = 12
    cors_origins: list[str] = ["http://localhost:3000"]
    max_upload_mb: int = 15
    max_audio_mb: int = 3

    ai_provider: Literal["mock", "gemini", "groq", "ollama"] = "mock"
    ai_fallbacks: list[str] = ["groq", "ollama", "mock"]
    ai_record: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_asr_model: str = "whisper-large-v3-turbo"
    ollama_url: str = ""
    ollama_model: str = "gemma4:e4b"
    speech_provider: Literal["mock", "sarvam", "groq"] = "mock"
    sarvam_api_key: str = ""
    ai_replay_tasks: list[str] = []    # tasks that use an existing replay even with real providers (make record)
    sarvam_stt_model: str = "saaras:v3"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_en_voice: str = "priya"     # must be a bulbul:v3 speaker; a wrong name is a 400
    llm_timeout_s: float = 30.0
    llm_daily_token_budget: int = 400_000

    github_token: str = ""
    seed_dir: str = str(REPO_ROOT / "seed")
    demo_mode: bool = True
    # hosted demo only: reset the demo data this often (0 = never), waiting until no viva is in progress
    demo_reset_hours: float = 24
    # created on startup if missing (an instructor who can add accounts); never overwritten afterwards
    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "Administrator"
    log_level: str = "info"

    @field_validator("database_url")
    @classmethod
    def _asyncpg(cls, v: str) -> str:
        return async_db_url(v)

    @model_validator(mode="after")
    def _safe_for_hosting(self):
        # a shared deployment with the public default secret lets anyone forge a session cookie
        if self.env in ("demo", "prod") and (self.jwt_secret == DEFAULT_SECRET or len(self.jwt_secret) < 32):
            raise ValueError("JWT_SECRET must be set to 32+ random characters when ENV is demo or prod "
                             "(python -c 'import secrets; print(secrets.token_urlsafe(48))')")
        return self

    @property
    def replay_dir(self) -> Path:
        return Path(self.seed_dir) / "replay"

    @property
    def github_cache_dir(self) -> Path:
        return Path(self.seed_dir) / "cache" / "github"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


settings = Settings()
