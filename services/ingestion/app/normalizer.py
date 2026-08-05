"""File type detection using python-magic (libmagic under the hood).

We never trust file extensions — always sniff the actual bytes.
"""

import magic

# Allowed MIME types (configured externally; this is the default safe set)
ALLOWED_MIME_TYPES: frozenset[str] = frozenset({
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
    "image/tiff",
    "video/mp4",
    "video/webm",
    "video/quicktime",
    "audio/mpeg",
    "audio/wav",
    "audio/ogg",
    "audio/flac",
    "text/plain",
    "application/pdf",
})


def detect_mime_type(data: bytes) -> str:
    """Detect MIME type from file bytes using libmagic.

    Args:
        data: Raw file content (first 8KB is sufficient for detection).

    Returns:
        MIME type string (e.g., 'image/jpeg').
    """
    return magic.from_buffer(data[:8192], mime=True)


def validate_mime_type(data: bytes, allowed: frozenset[str] | None = None) -> str:
    """Detect MIME type and validate it against the allowed set.

    Args:
        data: Raw file content.
        allowed: Set of allowed MIME types. Defaults to ALLOWED_MIME_TYPES.

    Returns:
        Detected MIME type string.

    Raises:
        ValueError: If the detected MIME type is not in the allowed set.
    """
    allowed_set = allowed if allowed is not None else ALLOWED_MIME_TYPES
    mime = detect_mime_type(data)
    if mime not in allowed_set:
        raise ValueError(
            f"File type '{mime}' is not allowed. "
            f"Allowed types: {sorted(allowed_set)}"
        )
    return mime
