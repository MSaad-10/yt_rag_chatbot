import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from src.youtube_rag.ingestion import ingest

parser = argparse.ArgumentParser(description="Ingest a YouTube transcript into PostgreSQL and FAISS.")
parser.add_argument("video_id")
parser.add_argument("--force", action="store_true")
args = parser.parse_args()
ingest(args.video_id, args.force)
