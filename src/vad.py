"""
Voice Activity Detection: buffer 16kHz PCM, use webrtcvad to detect speech vs silence.
Emits "end of utterance" when silence follows speech so STT can run.
"""
import logging
import webrtcvad

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
FRAME_MS = 20  # webrtcvad uses 10, 20, or 30 ms
FRAME_BYTES = SAMPLE_RATE * FRAME_MS // 1000 * 2  # 16-bit
SILENCE_MS = 500  # ms of silence after speech to emit "utterance done"
SILENCE_FRAMES = SILENCE_MS // FRAME_MS
MIN_SPEECH_MS = 200  # ignore very short bursts
MIN_SPEECH_FRAMES = MIN_SPEECH_MS // FRAME_MS


class VADBuffer:
    """
    Buffers 16kHz 16-bit PCM, runs webrtcvad.
    Calls on_speech_started() when user starts speaking (first speech frame after silence).
    Calls on_utterance(segment_bytes) when user stops speaking (silence after speech).
    """

    def __init__(
        self,
        on_utterance,
        *,
        on_speech_started=None,
        sample_rate: int = SAMPLE_RATE,
        frame_ms: int = FRAME_MS,
        silence_ms: int = SILENCE_MS,
        min_speech_ms: int = MIN_SPEECH_MS,
        aggressiveness: int = 2,
    ):
        self.on_utterance = on_utterance
        self.on_speech_started = on_speech_started
        self.sample_rate = sample_rate
        self.frame_ms = frame_ms
        self.frame_bytes = sample_rate * frame_ms // 1000 * 2
        self.silence_frames = silence_ms // frame_ms
        self.min_speech_frames = max(1, min_speech_ms // frame_ms)
        self.vad = webrtcvad.Vad(aggressiveness)
        self._buffer: list[bytes] = []
        self._carry = b""  # partial frame between pushes
        self._speech_frames = 0
        self._silence_frames = 0
        self._in_speech = False

    def push(self, pcm_16k_bytes: bytes) -> None:
        """Accept raw 16-bit mono PCM at 16kHz. May call on_utterance when utterance ends."""
        if self._carry:
            pcm_16k_bytes = self._carry + pcm_16k_bytes
            self._carry = b""
        offset = 0
        n = len(pcm_16k_bytes)
        while offset + self.frame_bytes <= n:
            frame = pcm_16k_bytes[offset : offset + self.frame_bytes]
            offset += self.frame_bytes
            is_speech = self.vad.is_speech(frame, self.sample_rate)
            self._process_frame(frame, is_speech)
        if offset < n:
            self._carry = bytes(pcm_16k_bytes[offset:])

    def _process_frame(self, frame: bytes, is_speech: bool) -> None:
        if is_speech:
            if not self._in_speech and self.on_speech_started:
                try:
                    self.on_speech_started()
                except Exception as e:
                    logger.exception("on_speech_started error: %s", e)
            self._silence_frames = 0
            self._speech_frames += 1
            self._in_speech = True
            self._buffer.append(frame)
        else:
            if self._in_speech:
                self._buffer.append(frame)
                self._silence_frames += 1
                if self._silence_frames >= self.silence_frames:
                    if self._speech_frames >= self.min_speech_frames:
                        segment = b"".join(self._buffer)
                        try:
                            self.on_utterance(segment)
                        except Exception as e:
                            logger.exception("on_utterance error: %s", e)
                    self._buffer = []
                    self._in_speech = False
                    self._speech_frames = 0
                    self._silence_frames = 0
            else:
                self._silence_frames = 0
                self._buffer = []

    def flush(self) -> None:
        """Reset state; useful on barge-in."""
        self._buffer = []
        self._carry = b""
        self._speech_frames = 0
        self._silence_frames = 0
        self._in_speech = False
