def format_timestamp(seconds: float) -> str:
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


def citation(metadata: dict) -> str:
    timestamp = int(metadata["start_seconds"])
    return f"[{format_timestamp(timestamp)}](https://www.youtube.com/watch?v={metadata['video_id']}&t={timestamp}s)"
