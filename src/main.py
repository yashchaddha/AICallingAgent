"""
FastAPI app with WebSocket route /ws for Twilio Media Streams.
Phase 1–4: decode mulaw->PCM, VAD, STT, RAG, LLM, TTS; send audio back to caller.
"""
import asyncio
import json
import logging
import re
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

# Load .env file if it exists
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)

from src.audio import mulaw_to_pcm_16k_bytes, pcm_16k_to_mulaw_8k
from src.intent import classify_intent
from src.llm import answer as llm_answer, chat as llm_chat
from src.rag import retrieve as rag_retrieve
from src.stt import transcribe as stt_transcribe
from src.tts import synthesize_16k as tts_synthesize
from src.twilio_ws import (
    decode_media_payload,
    get_event,
    get_media_format,
    get_media_payload_b64,
    get_media_track,
    get_stream_sid,
    parse_message,
    send_clear,
    send_media,
)
from src.vad import VADBuffer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Voice AI Agent")

# Opening greeting played when the call connects (sales agent at Flowrated)
OPENING_GREETING = (
    "Hello! I'm your sales agent at Flowrated. How can I help you today?"
)

# Sentinel: when the worker receives this, it plays the opening greeting (no STT)
class _OpeningGreetingSentinel:
    pass


OPENING_GREETING_SENTINEL = _OpeningGreetingSentinel()


def _split_sentences(text: str) -> list[str]:
    """Split on sentence-ending punctuation followed by space."""
    if not text or not text.strip():
        return []
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in parts if s.strip()]


async def _play_tts(websocket: WebSocket, sid: str, text: str, shared: dict) -> None:
    """Play TTS for the given text; respects cancel_tts. Sends entire sentences for smoother playback."""
    for sentence in _split_sentences(text):
        if shared.get("cancel_tts"):
            break
        if not sentence:
            continue
        pcm = tts_synthesize(sentence)
        if not pcm:
            continue
        if shared.get("cancel_tts"):
            break
        mulaw = pcm_16k_to_mulaw_8k(pcm)
        # Send entire sentence at once - Twilio buffers it smoothly
        # Chunking was causing choppy/stuttering audio
        if mulaw:
            await send_media(websocket, sid, mulaw)


async def _process_worker(
    websocket: WebSocket,
    stream_sid_ref: dict,
    queue: asyncio.Queue,
    shared: dict,
) -> None:
    """Background task: opening greeting on start, then STT -> intent -> RAG or chat -> TTS. Honors cancel_tts."""
    while True:
        segment = await queue.get()
        shared["cancel_tts"] = False
        sid = stream_sid_ref.get("value")
        if not sid:
            logger.warning("Dropping: stream_sid not yet set")
            shared["state"] = "listening"
            continue
        try:
            # Play opening greeting when call starts (sentinel from queue)
            if segment is OPENING_GREETING_SENTINEL:
                shared["state"] = "speaking"
                logger.info("Playing opening greeting")
                await _play_tts(websocket, sid, OPENING_GREETING, shared)
                shared["state"] = "listening"
                continue

            shared["state"] = "transcribing"
            text = stt_transcribe(segment)
            if not text:
                shared["state"] = "listening"
                continue
            logger.info("User: %s", text)
            shared["state"] = "thinking"
            intent = classify_intent(text)
            logger.info("Intent: %s", intent)
            if intent == "flowrated":
                chunks = rag_retrieve(text, k=3)
                reply = llm_answer(text, chunks)
            else:
                reply = llm_chat(text)
            logger.info("Agent: %s", reply)
            shared["state"] = "speaking"
            await _play_tts(websocket, sid, reply, shared)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.exception("Process error: %s", e)
        finally:
            shared["state"] = "listening"


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    stream_sid_ref: dict = {}
    shared: dict = {"state": "listening", "cancel_tts": False}
    media_count = 0
    queue: asyncio.Queue = asyncio.Queue()
    task = asyncio.create_task(_process_worker(websocket, stream_sid_ref, queue, shared))

    async def do_clear() -> None:
        sid = stream_sid_ref.get("value")
        if sid:
            await send_clear(websocket, sid)

    def on_speech_started() -> None:
        if shared.get("state") != "speaking":
            return
        asyncio.create_task(do_clear())
        shared["cancel_tts"] = True
        shared["state"] = "listening"
        vad.flush()

    def on_utterance(segment_bytes: bytes) -> None:
        try:
            queue.put_nowait(segment_bytes)
        except asyncio.QueueFull:
            logger.warning("Utterance queue full, dropping segment")

    vad = VADBuffer(on_utterance=on_utterance, on_speech_started=on_speech_started)

    try:
        while True:
            raw = await websocket.receive_text()
            data = parse_message(raw)
            if data is None:
                logger.warning("Invalid JSON received")
                continue

            event = get_event(data)
            if event == "connected":
                logger.info("Twilio connected: %s", json.dumps(data))
            elif event == "start":
                stream_sid_ref["value"] = get_stream_sid(data)
                fmt = get_media_format(data)
                logger.info("Stream start streamSid=%s mediaFormat=%s", stream_sid_ref["value"], fmt)
                # Queue opening greeting so the agent speaks first
                try:
                    queue.put_nowait(OPENING_GREETING_SENTINEL)
                except asyncio.QueueFull:
                    logger.warning("Queue full, skipping opening greeting")
            elif event == "media":
                track = get_media_track(data)
                if track == "outbound":
                    continue
                payload_b64 = get_media_payload_b64(data)
                if payload_b64:
                    mulaw_chunk = decode_media_payload(payload_b64)
                    media_count += 1
                    if media_count <= 3 or media_count % 500 == 0:
                        logger.info("Media chunk #%d length=%d", media_count, len(mulaw_chunk))
                    pcm_16k = mulaw_to_pcm_16k_bytes(mulaw_chunk)
                    vad.push(pcm_16k)
            elif event == "stop":
                logger.info("Stream stop; total media chunks=%d", media_count)
                break
            else:
                logger.debug("Unhandled event: %s", event)
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.exception("WebSocket error: %s", e)
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        try:
            await websocket.close()
        except Exception:
            pass
