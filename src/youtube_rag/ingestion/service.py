"""Store YouTube transcripts in PostgreSQL and chunk embeddings in FAISS."""

import argparse
import bisect
import hashlib
import json
import os
import shutil
from pathlib import Path

from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from youtube_transcript_api import RequestBlocked, TranscriptsDisabled, YouTubeTranscriptApi
from youtube_transcript_api.proxies import GenericProxyConfig

from ..config import (
    CHUNK_OVERLAP, CHUNK_SIZE, EMBEDDING_MODEL,
    index_directory,
)
from ..database.repository import index_is_current, load_transcript, save_index_state, save_transcript


def transcript_hash(segments: list[dict]) -> str:
    payload = json.dumps(segments, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def fetch_transcript(video_id: str, force: bool = False) -> list[dict]:
    cached = load_transcript(video_id)
    if cached and not force:
        print("Loading transcript from PostgreSQL...")
        return cached[0]

    proxy_url = os.getenv("YOUTUBE_PROXY")
    proxy = GenericProxyConfig(http_url=proxy_url, https_url=proxy_url) if proxy_url else None
    try:
        fetched = YouTubeTranscriptApi(proxy_config=proxy).fetch(video_id, languages=["en"])
        raw_segments = fetched.to_raw_data()
    except TranscriptsDisabled as error:
        raise RuntimeError(f"No captions are available for video {video_id}.") from error
    except RequestBlocked as error:
        if cached:
            print("YouTube blocked the refresh; using the PostgreSQL transcript.")
            return cached[0]
        raise RuntimeError("YouTube blocked this request and PostgreSQL has no cached transcript.") from error

    segments = [
        {
            "text": item["text"].strip(), "start": float(item["start"]),
            "duration": float(item.get("duration", 0)), "metadata": item,
        }
        for item in raw_segments if item["text"].strip()
    ]
    digest = transcript_hash(segments)
    save_transcript(video_id, segments, digest, {"language": "en", "segment_count": len(segments)})
    return segments


def build_documents(video_id: str, segments: list[dict]) -> list[Document]:
    offsets, parts, offset = [], [], 0
    for segment in segments:
        offsets.append(offset)
        parts.append(segment["text"])
        offset += len(segment["text"]) + 1
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, add_start_index=True
    )
    chunks = splitter.create_documents([" ".join(parts)])
    documents = []
    for number, chunk in enumerate(chunks):
        position = max(bisect.bisect_right(offsets, chunk.metadata["start_index"]) - 1, 0)
        segment = segments[position]
        documents.append(Document(page_content=chunk.page_content, metadata={
            "video_id": video_id, "chunk_number": number,
            "start_seconds": segment["start"],
            "end_seconds": segment["start"] + segment["duration"],
        }))
    return documents


def ingest(video_id: str, force: bool = False) -> str:
    segments = fetch_transcript(video_id, force=force)
    manifest = {
        "transcript_sha256": transcript_hash(segments), "embedding_model": EMBEDDING_MODEL,
        "chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP,
        "vector_store": "faiss",
    }
    vector_path = index_directory(video_id)
    index_files_exist = (vector_path / "index.faiss").is_file() and (vector_path / "index.pkl").is_file()
    if not force and index_is_current(video_id, manifest) and index_files_exist:
        print(f"FAISS index is current: {video_id}")
        return str(vector_path)

    # Preserve indexes created before the project moved generated data under data/faiss.
    legacy_path = Path("faiss_index") / video_id
    legacy_files_exist = (legacy_path / "index.faiss").is_file() and (legacy_path / "index.pkl").is_file()
    if not force and index_is_current(video_id, manifest) and legacy_files_exist:
        vector_path.mkdir(parents=True, exist_ok=True)
        shutil.copy2(legacy_path / "index.faiss", vector_path / "index.faiss")
        shutil.copy2(legacy_path / "index.pkl", vector_path / "index.pkl")
        print(f"Migrated legacy FAISS index to {vector_path}")
        return str(vector_path)

    documents = build_documents(video_id, segments)
    vector_path.mkdir(parents=True, exist_ok=True)
    vector_store = FAISS.from_documents(documents, OpenAIEmbeddings(model=EMBEDDING_MODEL))
    vector_store.save_local(str(vector_path))
    save_index_state(video_id, manifest, len(documents))
    print(f"Stored {len(documents)} vectors in FAISS index {vector_path}")
    return str(vector_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest a YouTube transcript into PostgreSQL and FAISS.")
    parser.add_argument("video_id")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    ingest(args.video_id, args.force)
