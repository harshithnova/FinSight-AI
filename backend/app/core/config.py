from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / "backend/.env", env_file_encoding="utf-8-sig")
    app_env: str = "development"
    database_path: Path = Path("data/finsight.sqlite3")
    frontend_origin: str = "http://localhost:3000"
    gemini_api_key: SecretStr = SecretStr("")

    research_max_tasks: int = Field(default=6, ge=1, le=6)
    research_max_tools: int = Field(default=8, ge=1, le=8)
    research_max_requests: int = Field(default=2, ge=1, le=2)
    research_timeout_seconds: int = Field(default=45, ge=1, le=120)
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_timeout_seconds: int = Field(default=20, ge=1, le=60)
    gemini_max_output_tokens: int = Field(default=512, ge=128, le=2048)
    gemini_max_input_chars: int = Field(default=600, ge=32, le=2000)
    gemini_max_retries: int = Field(default=0, ge=0, le=2)

    @property
    def agent_configured(self) -> bool:
        return bool(self.gemini_api_key.get_secret_value().strip())

    generated_dir: Path = Path("data/generated_reports")
    raw_dir: Path = Path("data/raw")
    upload_dir: Path = Path("data/intake")
    document_gemini: bool = False
    document_images: bool = False
    document_batch_size: int = Field(default=4, ge=1, le=6)
    document_max_requests: int = Field(default=1, ge=1, le=3)
    upload_max_pages: int = Field(default=1200, ge=1, le=5000)
    upload_timeout_seconds: int = Field(default=120, ge=1, le=300)
    max_pdf_bytes: int = Field(default=104857600, gt=0)
    chunk_size: int = 1200
    chunk_overlap: int = 150

    @property
    def storage(self):
        return (ROOT / self.raw_dir).resolve()
