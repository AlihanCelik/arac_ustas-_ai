from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import List

ROOT_DIR = Path(__file__).resolve().parents[3]
CLEAN_DATA_DIR = ROOT_DIR / "data" / "clean"


def _load_dotenv_if_present(env_path: Path) -> None:
    """Saf stdlib .env okuyucu (mevcut ortam değişkenlerini ezmez)."""
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError:
        return


def _parse_csv(raw: str) -> List[str]:
    items = [item.strip() for item in (raw or "").split(",") if item.strip()]
    return items or ["*"]


@dataclass(frozen=True)
class Settings:
    app_name: str = "Araç Ustası AI API"
    app_version: str = "2.0.0"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    # LLM ayarları
    llm_provider: str = "ollama"  # "ollama" | "openai_compatible"
    llm_model: str = "hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M"
    ollama_url: str = "http://localhost:11434"
    ollama_keep_alive: str = "10m"
    llm_base_url: str = "http://localhost:8001/v1"
    llm_api_key: str = ""
    llm_num_ctx: int = 4096
    llm_max_tokens: int = 768
    llm_temperature: float = 0.1
    llm_timeout_seconds: float = 120.0

    # Veri & DB
    clean_data_dir: str = str(CLEAN_DATA_DIR)
    database_path: str = str(ROOT_DIR / "data" / "arac_ustasi.db")

    # Güvenlik & HTTP
    cors_origins: List[str] = field(default_factory=lambda: ["*"])
    api_key: str = ""
    rate_limit_per_minute: int = 60
    max_history_turns: int = 5

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv_if_present(ROOT_DIR / ".env")
        db_raw = os.getenv("DATABASE_PATH", "data/arac_ustasi.db")
        db_path = Path(db_raw)
        if not db_path.is_absolute():
            db_path = ROOT_DIR / db_path

        clean_raw = os.getenv("CLEAN_DATA_DIR", str(CLEAN_DATA_DIR))
        clean_path = Path(clean_raw)
        if not clean_path.is_absolute():
            clean_path = ROOT_DIR / clean_path

        return cls(
            app_env=os.getenv("APP_ENV", "development").strip(),
            app_host=os.getenv("APP_HOST", "0.0.0.0").strip(),
            app_port=int(os.getenv("APP_PORT", "8000")),
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
            llm_provider=os.getenv("LLM_PROVIDER", "ollama").strip().lower(),
            llm_model=os.getenv("LLM_MODEL", "hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M").strip(),
            ollama_url=os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/"),
            ollama_keep_alive=os.getenv("OLLAMA_KEEP_ALIVE", "10m").strip(),
            llm_base_url=os.getenv("LLM_BASE_URL", "http://localhost:8001/v1").rstrip("/"),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_num_ctx=int(os.getenv("LLM_NUM_CTX", "4096")),
            llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "768")),
            llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0.1")),
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "120")),
            clean_data_dir=str(clean_path),
            database_path=str(db_path),
            cors_origins=_parse_csv(os.getenv("CORS_ORIGINS", "*")),
            api_key=os.getenv("API_KEY", "").strip(),
            rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "60")),
            max_history_turns=int(os.getenv("MAX_HISTORY_TURNS", "5")),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()
