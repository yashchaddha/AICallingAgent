"""
Mulaw <-> PCM and 8kHz <-> 16kHz conversions.
Twilio uses 8kHz mulaw; Whisper expects 16kHz; Piper outputs 16kHz PCM.
"""
import numpy as np
from scipy import signal

# Mulaw decode: use audioop on Python < 3.13, else fallback
try:
    import audioop
    _HAS_AUDIOOP = True
except ImportError:
    _HAS_AUDIOOP = False

# Mu-law expansion table (ITU-T G.711): 8-bit mulaw -> 16-bit linear PCM
# Precomputed for Python 3.13+ when audioop is removed
_MULAW_EXPAND = np.array([
    -32124, -31100, -30076, -29052, -28028, -27004, -25980, -24956,
    -23932, -22908, -21884, -20860, -19836, -18812, -17788, -16764,
    -15996, -15484, -14972, -14460, -13948, -13436, -12924, -12412,
    -11900, -11388, -10876, -10364, -9852, -9340, -8828, -8316,
    -7932, -7676, -7420, -7164, -6908, -6652, -6396, -6140,
    -5884, -5628, -5372, -5116, -4860, -4604, -4348, -4092,
    -3900, -3772, -3644, -3516, -3388, -3260, -3132, -3004,
    -2876, -2748, -2620, -2492, -2364, -2236, -2108, -1980,
    -1884, -1820, -1756, -1692, -1628, -1564, -1500, -1436,
    -1372, -1308, -1244, -1180, -1116, -1052, -988, -924,
    -876, -844, -812, -780, -748, -716, -684, -652,
    -620, -588, -556, -524, -492, -460, -428, -396,
    -372, -356, -340, -324, -308, -292, -276, -260,
    -244, -228, -212, -196, -180, -164, -148, -132,
    -120, -112, -104, -96, -88, -80, -72, -64,
    -56, -48, -40, -32, -24, -16, -8, 0,
    32124, 31100, 30076, 29052, 28028, 27004, 25980, 24956,
    23932, 22908, 21884, 20860, 19836, 18812, 17788, 16764,
    15996, 15484, 14972, 14460, 13948, 13436, 12924, 12412,
    11900, 11388, 10876, 10364, 9852, 9340, 8828, 8316,
    7932, 7676, 7420, 7164, 6908, 6652, 6396, 6140,
    5884, 5628, 5372, 5116, 4860, 4604, 4348, 4092,
    3900, 3772, 3644, 3516, 3388, 3260, 3132, 3004,
    2876, 2748, 2620, 2492, 2364, 2236, 2108, 1980,
    1884, 1820, 1756, 1692, 1628, 1564, 1500, 1436,
    1372, 1308, 1244, 1180, 1116, 1052, 988, 924,
    876, 844, 812, 780, 748, 716, 684, 652,
    620, 588, 556, 524, 492, 460, 428, 396,
    372, 356, 340, 324, 308, 292, 276, 260,
    244, 228, 212, 196, 180, 164, 148, 132,
    120, 112, 104, 96, 88, 80, 72, 64,
    56, 48, 40, 32, 24, 16, 8, 0,
], dtype=np.int16)


def _mulaw_to_pcm_bytes(mulaw_bytes: bytes) -> bytes:
    """Decode mu-law bytes to 16-bit PCM (little-endian), 8kHz."""
    if _HAS_AUDIOOP:
        return audioop.ulaw2lin(mulaw_bytes, 2)
    arr = np.frombuffer(mulaw_bytes, dtype=np.uint8)
    pcm = _MULAW_EXPAND[arr]
    return pcm.tobytes()


def _pcm_8k_to_16k(pcm_8k: bytes) -> bytes:
    """Resample 16-bit mono PCM from 8kHz to 16kHz."""
    samples = np.frombuffer(pcm_8k, dtype=np.int16)
    n = len(samples)
    up = signal.resample(samples, n * 2)
    out = np.clip(up, -32768, 32767).astype(np.int16)
    return out.tobytes()


def mulaw_to_pcm_16k_bytes(mulaw_bytes: bytes) -> bytes:
    """Decode Twilio's 8kHz mu-law to 16kHz mono 16-bit PCM bytes (for VAD/streaming)."""
    pcm_8k = _mulaw_to_pcm_bytes(mulaw_bytes)
    return _pcm_8k_to_16k(pcm_8k)


def mulaw_to_pcm_16k(mulaw_bytes: bytes) -> np.ndarray:
    """
    Decode Twilio's 8kHz mu-law to 16kHz mono float32 in [-1, 1] for Whisper.
    Returns numpy array (float32).
    """
    pcm_16k_bytes = mulaw_to_pcm_16k_bytes(mulaw_bytes)
    samples = np.frombuffer(pcm_16k_bytes, dtype=np.int16)
    return samples.astype(np.float32) / 32768.0


def pcm_16k_to_mulaw_8k(pcm_16k_bytes: bytes) -> bytes:
    """
    Resample 16-bit mono PCM 16kHz -> 8kHz and encode to mu-law for Twilio.
    Uses polyphase resampling for better anti-aliasing (telephony quality).
    Input: bytes from Piper (16-bit LE, 16kHz). Output: raw mu-law bytes.
    """
    samples = np.frombuffer(pcm_16k_bytes, dtype=np.int16)
    if len(samples) == 0:
        return b""
    # Polyphase resampling: 16k -> 8k (1:2 downsampling with anti-aliasing)
    down = signal.resample_poly(samples, 1, 2)
    pcm_8k = np.clip(down, -32768, 32767).astype(np.int16)
    return _pcm_to_mulaw(pcm_8k.tobytes())


def _pcm_to_mulaw(pcm_bytes: bytes) -> bytes:
    """Encode 16-bit PCM to mu-law (8-bit). Uses linear search or small table."""
    if _HAS_AUDIOOP:
        return audioop.lin2ulaw(pcm_bytes, 2)
    pcm = np.frombuffer(pcm_bytes, dtype=np.int16)
    # Inverse of expand: compress 16-bit to 8-bit mu-law
    mulaw = _linear_to_mulaw(pcm)
    return mulaw.astype(np.uint8).tobytes()


def _linear_to_mulaw(samples: np.ndarray) -> np.ndarray:
    """Convert 16-bit linear to 8-bit mu-law (ITU-T G.711), vectorized."""
    MULAW_MAX = 0x1FFF
    BIAS = 0x84
    s = np.array(samples, dtype=np.int32)
    sign = ((s >> 8) & 0x80).astype(np.uint8)
    s = np.where(sign, -s, s)
    x = np.minimum(np.abs(s), MULAW_MAX) + BIAS
    # Exponent: which power-of-2 band (0..7)
    exp = np.zeros_like(x, dtype=np.int32)
    for shift in range(8):
        mask = np.int32(0x4000 >> shift)
        exp = np.where(x & mask, 7 - shift, exp)
    mantissa = (x >> (exp + 3)) & 0x0F
    ulaw = (~(sign.astype(np.int32) | (exp << 4) | mantissa)) & 0xFF
    return ulaw.astype(np.uint8)
