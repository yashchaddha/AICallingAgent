"""
Twilio Media Streams WebSocket protocol helpers.
Parse connected/start/media/stop/mark; send media/mark/clear.
"""
import base64
import json
import logging

logger = logging.getLogger(__name__)


def parse_message(raw: str) -> dict | None:
    """Parse JSON message from Twilio. Returns None on failure."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def get_event(data: dict) -> str | None:
    """Extract event type from Twilio message."""
    return data.get("event") if isinstance(data, dict) else None


def get_stream_sid(data: dict) -> str | None:
    """Extract streamSid from start message (data['start']['streamSid'])."""
    if not isinstance(data, dict):
        return None
    start = data.get("start") or {}
    return start.get("streamSid") or data.get("streamSid")


def get_media_format(data: dict) -> dict:
    """Extract media format from start message."""
    if not isinstance(data, dict):
        return {}
    start = data.get("start") or {}
    return start.get("mediaFormat") or {}


def get_media_payload_b64(data: dict) -> str | None:
    """Extract base64 media payload from media message (data['media']['payload'])."""
    if not isinstance(data, dict):
        return None
    media = data.get("media") or {}
    return media.get("payload")


def get_media_track(data: dict) -> str | None:
    """Extract track from media message: 'inbound' (caller) or 'outbound'."""
    if not isinstance(data, dict):
        return None
    media = data.get("media") or {}
    return media.get("track")


def decode_media_payload(payload_b64: str) -> bytes:
    """Decode base64 media payload to raw bytes."""
    return base64.b64decode(payload_b64) if payload_b64 else b""


async def send_media(websocket, stream_sid: str, mulaw_bytes: bytes) -> None:
    """Send a media message to Twilio. Payload must be raw mulaw/8kHz, base64 encoded."""
    payload_b64 = base64.b64encode(mulaw_bytes).decode("ascii")
    msg = {
        "event": "media",
        "streamSid": stream_sid,
        "media": {"payload": payload_b64},
    }
    await websocket.send_text(json.dumps(msg))


async def send_mark(websocket, stream_sid: str, name: str) -> None:
    """Send a mark message so Twilio notifies when playback reaches this point."""
    msg = {"event": "mark", "streamSid": stream_sid, "mark": {"name": name}}
    await websocket.send_text(json.dumps(msg))


async def send_clear(websocket, stream_sid: str) -> None:
    """Clear Twilio's outbound audio buffer (for barge-in)."""
    msg = {"event": "clear", "streamSid": stream_sid}
    await websocket.send_text(json.dumps(msg))
