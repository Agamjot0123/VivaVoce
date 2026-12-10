from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[1]          # apps/api
REPO_ROOT = API_ROOT.parents[1]                          # project root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(str(REPO_ROOT / ".env"), ".env"), extra="ignore")

    app_name: str = "VivaVoce"
    env: Literal["dev", "demo", "prod", "test"] = "dev"
    # D01: SQLite locally, Postgres (postgresql+asyncpg://...) in Docker/prod
    database_url: str = f"sqlite+aiosqlite:///{API_ROOT / 'data' / 'vivavoce.db'}"
    # D03/D04: empty = in-process jobs + in-memory pub/sub
    redis_url: str = ""
    jobs_mode: Literal["inline", "background", "arq"] = "background"
    jwt_secret: str = "change-me-32-chars-minimum-xxxxxxxx"
    jwt_ttl_hours: int = 12
    cors_origins: list[str] = ["http://localhost:3000"]
    upload_dir: str = str(API_ROOT / "data" / "uploads")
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
    log_level: str = "info"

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
