"""
Speech-to-text via Faster-Whisper. Input 16kHz mono PCM (bytes or float32); returns text.
"""
import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

_model = None


def _get_model(device: str = "cpu", model_size: str = "base", download_root: str | Path | None = None):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(model_size, device=device, download_root=str(download_root) if download_root else None)
    return _model


def transcribe(
    pcm_16k: bytes | np.ndarray,
    *,
    model_size: str = "base",
    device: str = "cpu",
    sample_rate: int = 16000,
) -> str:
    """
    Transcribe 16kHz mono audio to text.
    pcm_16k: raw 16-bit PCM bytes, or float32 numpy array in [-1, 1].
    """
    if isinstance(pcm_16k, bytes):
        samples = np.frombuffer(pcm_16k, dtype=np.int16)
        audio = samples.astype(np.float32) / 32768.0
    else:
        audio = np.asarray(pcm_16k, dtype=np.float32)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    model = _get_model(device=device, model_size=model_size)
    # faster-whisper expects audio at the model's sampling rate (16kHz); we already pass 16kHz
    segments, info = model.transcribe(audio, language=None, vad_filter=True)
    text = " ".join(s.text.strip() for s in segments if s.text).strip()
    return text or ""
