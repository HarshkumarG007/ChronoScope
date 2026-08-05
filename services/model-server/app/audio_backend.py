"""faster-whisper audio transcription backend (M2-T4).

Wraps faster-whisper (CTranslate2) to provide audio and video
transcription with timestamped word-level output.
"""

import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class AudioBackend:
    """faster-whisper audio transcription backend.

    Lazy-loads the Whisper model on first use to avoid VRAM pressure
    during startup. Audio is extracted from video files via ffmpeg.
    """

    def __init__(
        self,
        model_size: str = "medium",
        device: str = "auto",
        compute_type: str = "int8",
    ) -> None:
        """Initialize the audio backend.

        Args:
            model_size: Whisper model size ('tiny', 'base', 'small', 'medium', 'large-v3').
            device: Inference device ('auto', 'cuda', 'cpu').
            compute_type: Quantization type ('int8', 'float16', 'float32').
        """
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._model: Any = None

    def _load_model(self) -> Any:
        """Lazy-load the faster-whisper model."""
        if self._model is None:
            try:
                from faster_whisper import WhisperModel

                self._model = WhisperModel(
                    self._model_size,
                    device=self._device,
                    compute_type=self._compute_type,
                )
                logger.info(
                    "Loaded faster-whisper %s (%s, %s).",
                    self._model_size,
                    self._device,
                    self._compute_type,
                )
            except ImportError:
                raise ImportError(
                    "faster-whisper not installed. Run: pip install faster-whisper"
                )
        return self._model

    def _extract_audio(self, media_bytes: bytes, suffix: str = ".mp4") -> bytes:
        """Extract WAV audio track from a media file using ffmpeg.

        Args:
            media_bytes: Raw video/audio bytes.
            suffix: Container extension hint (e.g., '.mp4', '.webm').

        Returns:
            Raw WAV bytes of the extracted audio.

        Raises:
            RuntimeError: If ffmpeg is not available or extraction fails.
        """
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp_in:
            tmp_in.write(media_bytes)
            tmp_in_path = tmp_in.name

        tmp_out_path = tmp_in_path + ".wav"
        try:
            result = subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", tmp_in_path,
                    "-vn",                # No video
                    "-acodec", "pcm_s16le",
                    "-ar", "16000",       # Whisper expects 16kHz
                    "-ac", "1",           # Mono
                    tmp_out_path,
                ],
                capture_output=True,
                timeout=120,
            )
            if result.returncode != 0:
                raise RuntimeError(f"ffmpeg failed: {result.stderr.decode()}")

            return Path(tmp_out_path).read_bytes()
        finally:
            Path(tmp_in_path).unlink(missing_ok=True)
            Path(tmp_out_path).unlink(missing_ok=True)

    def transcribe(
        self,
        media_bytes: bytes,
        language: str | None = None,
        is_video: bool = False,
    ) -> dict[str, Any]:
        """Transcribe audio or video content.

        Args:
            media_bytes: Raw audio (WAV/MP3/OGG) or video bytes.
            language: ISO 639-1 language code hint (None = auto-detect).
            is_video: If True, extracts audio track first via ffmpeg.

        Returns:
            Dict with:
              - text (str): Full transcript.
              - segments (list): List of {start, end, text} dicts.
              - language (str): Detected language code.
              - duration_seconds (float): Total audio duration.
        """
        model = self._load_model()

        if is_video:
            audio_bytes = self._extract_audio(media_bytes)
        else:
            audio_bytes = media_bytes

        # Write to temp file (faster-whisper requires a file path or numpy array)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            segments_iter, info = model.transcribe(
                tmp_path,
                language=language,
                beam_size=5,
                vad_filter=True,
            )
            segments = [
                {"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
                for s in segments_iter
            ]
            full_text = " ".join(s["text"] for s in segments)
            return {
                "text": full_text,
                "segments": segments,
                "language": info.language,
                "duration_seconds": info.duration,
            }
        finally:
            Path(tmp_path).unlink(missing_ok=True)
