"""EXIF and media metadata extraction.

Extracts embedded metadata from images (EXIF via exifread) and
video/audio files (container metadata via ffprobe subprocess call).
All extracted metadata is sanitized before storage.
"""

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import exifread


def extract_image_exif(data: bytes) -> dict[str, Any]:
    """Extract EXIF metadata from image bytes.

    Args:
        data: Raw image bytes.

    Returns:
        Dict of EXIF tag names to string values. Empty dict if no EXIF.
    """
    import io

    tags = exifread.process_file(io.BytesIO(data), stop_tag="UNDEF", details=False)
    return {str(k): str(v) for k, v in tags.items()}


def extract_video_metadata(data: bytes, suffix: str = ".mp4") -> dict[str, Any]:
    """Extract video/audio metadata using ffprobe.

    Writes data to a temp file (ffprobe requires a file path) and calls
    ffprobe to extract stream/container information.

    Args:
        data: Raw video/audio bytes.
        suffix: File extension hint for ffprobe (e.g., '.mp4', '.webm').

    Returns:
        Dict of metadata extracted by ffprobe (format + streams).
        Returns empty dict if ffprobe is not available or fails.
    """
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        result = subprocess.run(
            [
                "ffprobe",
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                tmp_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        Path(tmp_path).unlink(missing_ok=True)

        if result.returncode != 0:
            return {"ffprobe_error": result.stderr}

        return json.loads(result.stdout)
    except (subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError) as exc:
        return {"ffprobe_unavailable": str(exc)}


def sanitize_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Remove potentially sensitive or oversized metadata fields.

    Strips GPS coordinates, software version strings, and any value
    that exceeds 2KB (e.g., embedded thumbnails serialized as strings).

    Args:
        metadata: Raw extracted metadata dict.

    Returns:
        Sanitized metadata dict.
    """
    _SENSITIVE_KEYS = frozenset({
        "GPS GPSLatitude", "GPS GPSLongitude", "GPS GPSAltitude",
        "GPS GPSLatitudeRef", "GPS GPSLongitudeRef",
        "Image Software", "MakerNote",
    })
    sanitized: dict[str, Any] = {}
    for k, v in metadata.items():
        if k in _SENSITIVE_KEYS:
            continue
        serialized = str(v)
        if len(serialized) > 2048:
            continue
        sanitized[k] = serialized
    return sanitized
