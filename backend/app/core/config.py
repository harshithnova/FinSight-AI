from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / "backend/.env", env_file_encoding="utf-8-sig")
    app_env: str = "development"
    database_path: Path = Path("data/finsight.sqlite3")
    frontend_origin: str = "http://localhost:3000"
    gemini_api_key: SecretStr = SecretStr("")

    @property
    def agent_configured(self) -> bool:
        return bool(self.gemini_api_key.get_secret_value().strip())

    raw_dir: Path = Path("data/raw")
    max_pdf_bytes: int = 104857600
    chunk_size: int = 1200
    chunk_overlap: int = 150

    @property
    def storage(self):
        return (ROOT / self.raw_dir).resolve()
