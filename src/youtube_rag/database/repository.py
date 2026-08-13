"""PostgreSQL persistence for videos, transcript segments, and index manifests."""

from datetime import UTC, datetime

from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text, create_engine, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from ..config import require_setting


class Base(DeclarativeBase):
    pass


class Video(Base):
    __tablename__ = "videos"

    video_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en")
    transcript_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    transcript_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))
    segments: Mapped[list["TranscriptSegment"]] = relationship(
        back_populates="video", cascade="all, delete-orphan", order_by="TranscriptSegment.position"
    )


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.video_id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    raw_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    video: Mapped[Video] = relationship(back_populates="segments")


class VectorIndexState(Base):
    __tablename__ = "vector_index_states"

    video_id: Mapped[str] = mapped_column(ForeignKey("videos.video_id", ondelete="CASCADE"), primary_key=True)
    transcript_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(100), nullable=False)
    chunk_size: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_overlap: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False)
    vector_store: Mapped[str] = mapped_column(String(100), default="faiss", nullable=False)
    indexed_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


def session_factory():
    engine = create_engine(require_setting("DATABASE_URL"), pool_pre_ping=True)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def load_transcript(video_id: str) -> tuple[list[dict], dict] | None:
    with session_factory()() as session:
        video = session.get(Video, video_id)
        if not video:
            return None
        segments = [
            {
                "text": segment.text,
                "start": segment.start_seconds,
                "duration": segment.duration_seconds,
                "metadata": segment.raw_metadata,
            }
            for segment in video.segments
        ]
        return segments, video.transcript_metadata


def save_transcript(video_id: str, segments: list[dict], transcript_sha256: str, metadata: dict) -> None:
    with session_factory()() as session:
        video = session.get(Video, video_id)
        if video is None:
            video = Video(
                video_id=video_id,
                source_url=f"https://www.youtube.com/watch?v={video_id}",
                transcript_sha256=transcript_sha256,
            )
            session.add(video)
        video.transcript_sha256 = transcript_sha256
        video.transcript_metadata = metadata
        video.updated_at = datetime.now(UTC)
        session.execute(delete(TranscriptSegment).where(TranscriptSegment.video_id == video_id))
        session.flush()
        session.add_all(
            TranscriptSegment(
                video_id=video_id,
                position=position,
                text=segment["text"],
                start_seconds=segment["start"],
                duration_seconds=segment["duration"],
                raw_metadata=segment.get("metadata", {}),
            )
            for position, segment in enumerate(segments)
        )
        session.commit()


def index_is_current(video_id: str, expected: dict) -> bool:
    with session_factory()() as session:
        state = session.get(VectorIndexState, video_id)
        return bool(state and all(getattr(state, key) == value for key, value in expected.items()))


def save_index_state(video_id: str, manifest: dict, chunk_count: int) -> None:
    with session_factory()() as session:
        state = session.get(VectorIndexState, video_id)
        if state is None:
            state = VectorIndexState(video_id=video_id, **manifest, chunk_count=chunk_count)
            session.add(state)
        for key, value in manifest.items():
            setattr(state, key, value)
        state.chunk_count = chunk_count
        state.indexed_at = datetime.now(UTC)
        session.commit()
