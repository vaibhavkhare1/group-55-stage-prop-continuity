"""Central configuration. Values come from environment / .env, never hard-coded secrets."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DEFAULT_DB = ROOT / "src" / "data" / "build" / "continuity.db"
DB_PATH = Path(os.getenv("CONTINUITY_DB") or DEFAULT_DB)
if not DB_PATH.is_absolute():
    DB_PATH = ROOT / DB_PATH

PRODUCTION_ID = "P-01"
CURRENT_REVISION = "R3"
RULE_SET = "rules-v1"


def ollama_host() -> str:
    return os.getenv("OLLAMA_HOST", "http://localhost:11434")


def ollama_model() -> str:
    return os.getenv("OLLAMA_MODEL", "llama3.1:8b")


def notify_webhook_url() -> str:
    # read lazily so tests can change it at runtime
    return os.getenv("NOTIFY_WEBHOOK_URL", "")
