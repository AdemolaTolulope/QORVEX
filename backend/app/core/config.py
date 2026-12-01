"""Environment-based configuration for the QORVEX backend."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    """Application settings.

    Every field can be overridden with an environment variable prefixed by
    ``QORVEX_`` (for example ``QORVEX_STORAGE_DIR``) or through a ``.env``
    file placed at the repository root.
    """

    model_config = SettingsConfigDict(
        env_prefix="QORVEX_",
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "QORVEX"
    app_version: str = "1.0.0"
    environment: str = "development"
    api_prefix: str = "/api"
    log_level: str = "INFO"
    log_json: bool = False

    storage_dir: Path = Field(default=REPO_ROOT / "storage")
    database_url: str = ""

    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    max_sequence_length: int = 2_000_000
    max_upload_bytes: int = 50_000_000
    max_variant_sequence_length: int = 200_000
    max_orfs_returned: int = 2000

    random_seed: int = 20251201

    # External structure services. When disabled (or unreachable) QORVEX
    # still works; structure lookup then reports the limitation explicitly.
    enable_external_structures: bool = True
    rcsb_search_url: str = "https://search.rcsb.org/rcsbsearch/v2/query"
    rcsb_data_url: str = "https://data.rcsb.org/rest/v1/core"
    rcsb_file_url: str = "https://files.rcsb.org/download"
    alphafold_api_url: str = "https://alphafold.ebi.ac.uk/api/prediction"
    external_timeout_seconds: float = 25.0
    structure_cache_ttl_hours: int = 24

    # Optional LLM-assisted scientific writing. Disabled by default: the
    # deterministic report generator never depends on an external model.
    llm_enabled: bool = False
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 60.0

    @property
    def db_path(self) -> Path:
        if self.database_url:
            # Only SQLite URLs are supported by the bundled storage layer.
            prefix = "sqlite:///"
            if not self.database_url.startswith(prefix):
                raise ValueError("QORVEX_DATABASE_URL must be a sqlite:/// URL")
            return Path(self.database_url[len(prefix) :])
        return self.storage_dir / "qorvex.db"

    @property
    def artifacts_dir(self) -> Path:
        return BACKEND_ROOT / "app" / "machine_learning" / "artifacts"

    @property
    def datasets_dir(self) -> Path:
        return REPO_ROOT / "datasets"

    def ensure_directories(self) -> None:
        for path in (
            self.storage_dir,
            self.storage_dir / "projects",
            self.storage_dir / "uploads",
            self.storage_dir / "exports",
            self.storage_dir / "reports",
            self.storage_dir / "structures",
            self.storage_dir / "models",
            self.artifacts_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
