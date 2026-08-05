"""Content hashing utilities for the ingestion service.

Provides SHA-256 cryptographic hashing and perceptual hashing (pHash/dHash)
for image and video frame content — used for deduplication and near-duplicate
detection without requiring model inference.
"""

import hashlib
import io
from pathlib import Path

import imagehash
from PIL import Image


def sha256_hash_bytes(data: bytes) -> str:
    """Compute SHA-256 hash of raw bytes.

    Args:
        data: Raw file content.

    Returns:
        Lowercase hex-encoded SHA-256 digest (64 chars).
    """
    return hashlib.sha256(data).hexdigest()


def sha256_hash_file(path: Path) -> str:
    """Compute SHA-256 hash of a file, reading in 64KB chunks for memory efficiency.

    Args:
        path: Path to the file.

    Returns:
        Lowercase hex-encoded SHA-256 digest.
    """
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def perceptual_hash(image_data: bytes) -> str:
    """Compute perceptual hash (pHash) of an image.

    Perceptual hashing produces similar hashes for visually similar images
    (e.g., re-encoded, slightly cropped, or resized versions).

    Args:
        image_data: Raw image bytes (JPEG, PNG, WebP, etc.).

    Returns:
        Hex string of the pHash (16 chars).

    Raises:
        ValueError: If the image data cannot be decoded.
    """
    try:
        img = Image.open(io.BytesIO(image_data))
        return str(imagehash.phash(img))
    except Exception as exc:
        raise ValueError(f"Cannot compute perceptual hash: {exc}") from exc


def difference_hash(image_data: bytes) -> str:
    """Compute difference hash (dHash) of an image.

    Faster than pHash; good for detecting near-identical images with
    minor transformations.

    Args:
        image_data: Raw image bytes.

    Returns:
        Hex string of the dHash (16 chars).

    Raises:
        ValueError: If the image data cannot be decoded.
    """
    try:
        img = Image.open(io.BytesIO(image_data))
        return str(imagehash.dhash(img))
    except Exception as exc:
        raise ValueError(f"Cannot compute difference hash: {exc}") from exc


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """Compute Hamming distance between two perceptual hash strings.

    A distance of 0 means identical; distances < 10 are typically near-duplicates.

    Args:
        hash_a: First hash hex string.
        hash_b: Second hash hex string.

    Returns:
        Integer Hamming distance.
    """
    h1 = imagehash.hex_to_hash(hash_a)
    h2 = imagehash.hex_to_hash(hash_b)
    return h1 - h2
