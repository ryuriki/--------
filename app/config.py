from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from dotenv import load_dotenv

load_dotenv(override=False)


@dataclass(slots=True)
class Settings:
    """Runtime configuration for the Streamlit app."""

    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", "data")))
    notion_api_key: str | None = os.getenv("NOTION_API_KEY")
    notion_database_id: str | None = os.getenv("NOTION_DATABASE_ID")

    def __post_init__(self) -> None:
        self.data_dir = self.data_dir.expanduser().resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        for subdir in self.required_subdirs():
            (self.data_dir / subdir).mkdir(parents=True, exist_ok=True)

    def required_subdirs(self) -> Iterable[str]:
        return ("pdf", "figures", "gen", "logs")

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.data_dir / 'papers.db'}"

    def sections_path(self, paper_id: int) -> Path:
        return self.pdf_dir / f"{paper_id}_sections.json"

    @property
    def pdf_dir(self) -> Path:
        return self.data_dir / "pdf"

    @property
    def figures_dir(self) -> Path:
        return self.data_dir / "figures"

    @property
    def gen_dir(self) -> Path:
        return self.data_dir / "gen"

    @property
    def ingest_log_dir(self) -> Path:
        return self.data_dir / "logs"

    def notion_configured(self) -> bool:
        return bool(self.notion_api_key and self.notion_database_id)


settings = Settings()
