"""Settings and paths. Secrets come from .env and are never logged."""

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
SOURCES_FILE = ROOT / "config" / "sources.yaml"
DB_FILE = ROOT / "data" / "radar.db"


@dataclass(frozen=True)
class Feed:
    id: str
    name: str
    url: str
    max_pages: int = 1


def load_feeds(path: Path = SOURCES_FILE) -> list[Feed]:
    feeds = [Feed(**row) for row in yaml.safe_load(path.read_text())["feeds"]]
    ids = [f.id for f in feeds]
    if len(ids) != len(set(ids)):
        raise ValueError("source ids in sources.yaml must be unique")
    return feeds


def secret(name: str) -> str:
    load_dotenv(ROOT / ".env")
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is empty. Add it to the .env file, then run this again.")
    return value
