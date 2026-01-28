"""
TTS via Piper. text -> 16-bit PCM 16kHz mono bytes.
Model path from PIPER_MODEL_PATH or data/piper_models/.
"""
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_DIR = PROJECT_ROOT / "data" / "piper_models"
_voice = None


def _get_model_path() -> Path:
    path = os.environ.get("PIPER_MODEL_PATH")
    if path:
        return Path(path)
    d = DEFAULT_MODEL_DIR
    # Look for first .onnx in dir
    if d.exists():
        for f in d.iterdir():
            if f.suffix == ".onnx":
                return f
    raise FileNotFoundError(
        "No Piper model found. Set PIPER_MODEL_PATH to a path like /path/to/voice.onnx, "
        "or put a .onnx model in data/piper_models/"
    )


def _load_voice():
    global _voice
    if _voice is None:
        from piper.voice import PiperVoice
        path = _get_model_path()
        _voice = PiperVoice.load(str(path))
    return _voice


def synthesize(text: str) -> bytes:
    """
    Return 16-bit PCM mono bytes at the model's sample rate (often 22.05k or 16k).
    Uses PiperVoice.synthesize() -> AudioChunk and concatenates audio_int16_bytes.
    """
    if not text or not text.strip():
        return b""
    voice = _load_voice()
    try:
        chunks = list(voice.synthesize(text))
        if not chunks:
            return b""
        return b"".join(c.audio_int16_bytes for c in chunks)
    except Exception as e:
        logger.exception("Piper synthesize failed: %s", e)
        return b""


def synthesize_16k(text: str) -> bytes:
    """Return 16-bit PCM at 16kHz (resample if model uses different rate)."""
    raw = synthesize(text)
    if not raw:
        return b""
    try:
        voice = _load_voice()
        rate = getattr(voice, "config", None) and getattr(voice.config, "sample_rate", None)
    except Exception:
        rate = None
    if rate == 16000 or rate is None:
        return raw
    import numpy as np
    from scipy import signal
    samples = np.frombuffer(raw, dtype=np.int16)
    n = len(samples)
    out_len = int(round(n * 16000 / rate))
    resampled = signal.resample(samples, out_len)
    return np.clip(resampled, -32768, 32767).astype(np.int16).tobytes()
