"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

EMBEDDING_MODEL = "text-embedding-3-small"
CHAT_MODEL = "gpt-4.1"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
DEFAULT_K = 4
INDEX_ROOT = Path("data/faiss")


def require_setting(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def index_directory(video_id: str) -> Path:
    return INDEX_ROOT / video_id
