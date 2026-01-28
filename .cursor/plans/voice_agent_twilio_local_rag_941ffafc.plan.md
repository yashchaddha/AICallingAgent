---
name: Voice Agent Twilio Local RAG
overview: Build a real-time voice support agent that uses Twilio for the phone line and runs STT (Faster-Whisper), RAG (ChromaDB + Ollama), and TTS (Piper) locally. The app is a FastAPI WebSocket server exposed via Ngrok, processing 8kHz mulaw from Twilio and streaming answers back as mulaw.
todos: []
isProject: false
---

# Real-Time Voice Agent: Twilio + Local Intelligence

## Architecture

```mermaid
flowchart LR
  subgraph cloud [Twilio Cloud]
    Phone[Phone Call]
    WS_T[Media Streams WS]
  end
  
  subgraph tunnel [Ngrok]
    Ngrok[Ngrok Tunnel]
  end
  
  subgraph local [Local Server]
    FastAPI[FastAPI /ws]
    MulawDec[Mulaw 8k to PCM 16k]
    VAD[VAD]
    Whisper[Faster-Whisper]
    Chroma[ChromaDB]
    Ollama[Ollama/Llama3]
    Piper[Piper TTS]
    PCM2Mulaw[PCM to Mulaw 8k]
  end
  
  Phone --> WS_T
  WS_T <-->|wss| Ngrok
  Ngrok <--> FastAPI
  FastAPI --> MulawDec --> VAD --> Whisper
  Whisper --> Chroma
  Chroma --> Ollama
  Ollama --> Piper --> PCM2Mulaw --> FastAPI --> WS_T
```

**Data flow (the "sandwich")**: Twilio streams base64 mulaw 8kHz over WebSocket. The server decodes and resamples to 16kHz PCM for Whisper, runs VAD to segment speech, transcribes with Faster-Whisper, retrieves from ChromaDB, generates with Ollama, synthesizes with Piper, then re-encodes to mulaw 8kHz and sends JSON `media` messages back. For barge-in, sending `{"event":"clear","streamSid":"..."}` empties Twilio’s playback buffer while the TTS loop is stopped.

---

## Project Structure

Proposed layout under [Voice AI Agent](.):

- **`requirements.txt`** – Python deps (fastapi, uvicorn, websockets, faster-whisper, chromadb, langchain, piper-tts, scipy, numpy, webrtcvad/silero-vad, httpx for Ollama).
- **`src/`**
  - **`main.py`** – FastAPI app, WebSocket route `/ws`, wires Twilio message handling and the voice pipeline.
  - **`twilio_ws.py`** – Twilio protocol: parse `connected`/`start`/`media`/`stop`/`mark`, send `media`/`mark`/`clear`; hold `stream_sid` from `start`.
  - **`audio.py`** – Mulaw ↔ PCM and 8kHz ↔ 16kHz (mulaw decode, then resample with scipy; PCM→mulaw for outbound). Use buffers/chunk size aligned with Twilio (e.g. 20ms).
  - **`vad.py`** – Voice activity: buffer incoming PCM, run webrtcvad (or silero-vad), emit “utterance done” so Phase 2 can invoke Whisper.
  - **`stt.py`** – Wrapper around faster-whisper: input 16kHz PCM (float or int16), return text.
  - **`rag.py`** – LangChain + ChromaDB: query top-k (e.g. 3) chunks, return context strings for the prompt.
  - **`llm.py`** – Ollama client: “Answer using only this context: …” + question; optional streaming for Phase 4.
  - **`tts.py`** – Piper: text → 16kHz PCM (or model’s rate then resample to 16k); stream by sentence if needed.
  - **`pipeline.py`** – Orchestrator: receive PCM segments from VAD → STT → RAG+LLM → TTS → PCM→mulaw → queue out to Twilio; listens for “user spoke” and `clear`+cancel TTS when bot is speaking (Phase 5).
- **`scripts/ingest.py`** – Ingest script: load PDFs/texts, split (e.g. RecursiveCharacterTextSplitter), embed (e.g. HuggingFace or sentence-transformers), persist ChromaDB under `data/chroma` or similar.
- **`data/`** – `knowledge/` for PDFs; `chroma/` for ChromaDB; optional `piper_models/` if bundling a Piper model.
- **`docs/`** – One-page setup: Twilio number, TwiML Bin, Ngrok, env vars, how to run ingest and the server.

Use **FastAPI** (not Flask) and **native ASGI WebSockets** so one event loop can handle Twilio I/O, VAD, and TTS without blocking. Twilio’s docs use Flask; the WebSocket message formats are the same; we’ll implement the same events in FastAPI.

---

## Phase 1: “Hello World” of Audio

**Goal:** Call connects; server receives stream and can log/later send silence or minimal audio.

- **FastAPI app**: Single WebSocket route `/ws`. On connect, loop reading `await websocket.receive_text()`, parse JSON, branch on `data["event"]`.
- **Twilio handshake**: On `connected`, log. On `start`, store `stream_sid = data["start"]["streamSid"] `and `media_format` (mulaw, 8000, 1 channel). On `media`, decode `data["media"]["payload"] `with base64, log length (and optionally log one sample). On `stop`, break loop and close.
- **TwiML**: For inbound calls, use **bidirectional** stream so we can send audio back. TwiML Bin body:
  - `<Response><Connect><Stream url="wss://YOUR_NGROK_URL/ws"/></Connect></Response>`  

(No `<Dial>` if the bot answers the call; the call is “answered” by Twilio and all audio goes over the stream.)

- **Ngrok**: Run `ngrok http 8000` (or whatever port the app uses). Put the `wss://…` URL into the TwiML Bin and point the Twilio number’s “A Call Comes In” to that TwiML Bin.
- **Deliverable**: Call the number → server logs `connected`, `start`, and a continuous stream of `media` chunk sizes. No playback yet.

**Files to add:** [src/main.py](src/main.py) (app + `/ws`), [src/twilio_ws.py](src/twilio_ws.py) (message parsing and `stream_sid`), minimal [requirements.txt](requirements.txt) (fastapi, uvicorn, python-multipart).

---

## Phase 2: The “Ears” (Transcription)

**Goal:** Terminal shows “User: &lt;transcribed text&gt;” when the user stops speaking.

- **Audio decoding**: In [src/audio.py](src/audio.py), implement:
  - `mulaw_to_pcm_16k(mulaw_bytes: bytes) -> bytes` or `np.ndarray`: decode mulaw (e.g. via `audioop.ulaw2lin` on Python &lt;3.13, or a tiny lookup table / scipy/sox); then resample 8k→16k (e.g. `scipy.signal.resample` or `scipy.signal.decimate`/`resample_poly`). Output 16-bit PCM or float32 for Whisper.
- **VAD**: In [src/vad.py](src/vad.py), buffer chunks (e.g. 20ms) into a ring buffer or list. Use **webrtcvad** (or **silero-vad**) to mark “speech” vs “silence”. When you see a run of silence after speech (e.g. 300–600 ms), emit “end of utterance” and pass the buffered PCM segment to the STT step.
- **STT**: In [src/stt.py](src/stt.py), load Faster-Whisper once (e.g.  `WhisperModel("base" or "small", device="cpu")`). Expose something like `transcribe(pcm_16k_bytes_or_float) -> str`. Faster-Whisper expects 16kHz mono; use numpy and ensure dtype/sample rate match.
- **Wiring in pipeline**: From the WebSocket handler, push decoded PCM into the VAD buffer. When VAD signals “utterance done”, run `stt.transcribe(buffer)`, log `User: {text}`, and clear the buffer for the next utterance.
- **Deliverable**: Speaking into the phone yields “User: How do I reset my password?” (or similar) in the terminal. No LLM/TTS yet.

**Dependencies:** faster-whisper, webrtcvad (or silero-vad), scipy, numpy. If Python ≥3.13, avoid `audioop` and use a small mulaw decode (e.g. from a public snippet or scipy/sox-style conversion).

---

## Phase 3: The “Brain” (RAG and Knowledge)

**Goal:** Each user question is answered using only retrieved doc chunks and the local LLM.

- **Ingestion**: [scripts/ingest.py](scripts/ingest.py)
  - Load from `data/knowledge/` (PDFs: PyMuPDF or pypdf; txt as-is). Split with LangChain’s `RecursiveCharacterTextSplitter` (e.g. chunk_size=500, overlap=50).
  - Embed with a local model (e.g. `sentence-transformers`) or LangChain’s Chroma default; persist collection in `data/chroma/`.
  - CLI: `python scripts/ingest.py [--path data/knowledge]`
- **RAG**: [src/rag.py](src/rag.py)
  - Load ChromaDB collection from the same path. Expose `retrieve(question: str, k: int = 3) -> list[str]` returning top-k chunk texts.
- **LLM**: [src/llm.py](src/llm.py)
  - POST to `http://localhost:11434/api/generate` (Ollama) with prompt: “Answer the question using only the following context. If the context does not contain the answer, say so. Context: … Question: …”. Model name configurable (e.g. llama3, mistral). Return full response string (streaming optional for Phase 4).
- **Pipeline**: After STT returns `user_text`, call `rag.retrieve(user_text)`, then `llm.answer(question=user_text, context=chunks)`, and store the result for Phase 4. For Phase 3, log “Agent: &lt;answer&gt;”.
- **Deliverable**: User asks “How do I reset my password?” → logs “Agent: &lt;answer from docs + Llama&gt;”. No voice output yet.

**Dependencies:** chromadb, langchain, langchain-chroma (or chroma’s langchain integration), sentence-transformers or Chroma default embedding, httpx or requests for Ollama. System assumption: Ollama is already running with a chosen model.

---

## Phase 4: The “Mouth” (Speaking Back)

**Goal:** Agent’s answer is spoken to the caller over the same call.

- **TTS**: [src/tts.py](src/tts.py)
  - Load Piper (e.g. `PiperVoice.load("path/to/model.onnx")`). Ensure model is 16kHz or resample output to 16kHz. Implement `synthesize(text: str) -> bytes` returning 16-bit PCM, 16kHz mono (or a generator for streaming by sentence).
- **Outbound encoding**: In [src/audio.py](src/audio.py), add `pcm_16k_to_mulaw_8k(pcm_16k_bytes: bytes) -> bytes`: resample 16k→8k, then encode to mulaw. Output must be raw mulaw (no WAV headers) as per Twilio docs.
- **Sending to Twilio**: In [src/twilio_ws.py](src/twilio_ws.py), add `send_media(websocket, stream_sid, mulaw_bytes)` that sends `{"event":"media","streamSid":stream_sid,"media":{"payload": base64.b64encode(mulaw_bytes).decode()}}`. Optionally send `mark` after a logical “sentence” or chunk so you know when it’s played (for Phase 5).
- **Pipeline**: After LLM returns `answer_text`, split into sentences (e.g. simple `re.split(r'[.!?]+', text) `or nltk). For each sentence, run Piper → PCM → mulaw, then `send_media(…)`. Optionally feed LLM output token-by-token and flush on sentence boundaries for lower latency.
- **Deliverable**: Caller asks a question and hears the agent’s answer. End-to-end voice loop works, without barge-in.

---

## Phase 5: The “Interrupt” (Barge-In)

**Goal:** If the user talks while the bot is speaking, playback stops and the bot listens to the new query.

- **Listening while speaking**: The WebSocket receive loop must never be blocked by TTS. Use one of:
  - **Async**: Run “send TTS” in a task and keep the main loop calling `receive_text()` so every incoming `media` is still pushed into the VAD buffer;
  - Or a **thread**: TTS runs in a thread, and a shared “cancel_tts” flag is set when VAD detects speech during playback.
- **Kill switch**: When VAD reports “speech started” (or “utterance in progress”) while the pipeline state is “bot is speaking”:
  - Send Twilio **clear**: `{"event":"clear","streamSid": stream_sid}` so Twilio flushes its outbound buffer.
  - Set “cancel_tts” so the TTS/LLM loop stops sending new audio and yields control back to listening.
  - Optionally reset VAD and STT buffer for the new utterance.
- **State machine**: Simple states: `listening` | `transcribing` | `thinking` | `speaking`. Transition `speaking` → `listening` on “user speech detected” and then run clear + cancel.
- **Deliverable:** User interrupts mid-sentence; playback stops immediately and the next thing the user says is transcribed and answered.

---

## Technical Details

| Item | Choice |

|------|--------|

| Mulaw / resample | Decode mulaw to PCM (audioop or custom); 8k→16k and 16k→8k via scipy (e.g. `resample_poly`). On Python ≥3.13, avoid deprecated audioop. |

| VAD | webrtcvad (aggressive=2 or 3) with 10/20/30ms frames; or silero-vad for potentially better accuracy at slightly higher CPU cost. |

| Whisper | faster-whisper; 16kHz mono float32 or int16; small/base on CPU is usually enough. |

| ChromaDB | Persist to `data/chroma`; same embedding model at ingest and query. |

| Ollama | Default `localhost:11434`; model name in env (e.g. `OLLAMA_MODEL=llama3`). |

| Piper | One 16kHz English model (e.g. from Piper’s releases); store path in env or under `data/piper_models/`. |

| Twilio | Bidirectional stream only; use `streamSid` from `start` in every `media`/`clear`/`mark`. |

---

## Environment and Operations

- **Env vars**: `NGROK_URL` or pass wss URL into TwiML manually; `OLLAMA_MODEL`; `CHROMA_PERSIST_DIR`; `PIPER_MODEL_PATH`; optional `LOG_LEVEL`.
- **Run order**: (1) Ingest once: `python scripts/ingest.py`. (2) Start Ollama and leave it running. (3) Start app: `uvicorn src.main:app --host 0.0.0.0 --port 8000`. (4) Start Ngrok: `ngrok http 8000`. (5) Set Twilio number → TwiML Bin → `wss://&lt;ngrok-host&gt;/ws`.
- **TwiML for answering the call**: Use `<Connect><Stream url="wss://..."/></Connect>` so the call is answered by the stream; no `<Dial>` unless you want to forward to another number after the bot.

---

## Implementation Order

1. **Phase 1** – FastAPI + `/ws`, Twilio message parse, log `media`; TwiML + Ngrok so a call connects and streams.
2. **Phase 2** – Audio mulaw→PCM→16k, VAD, Faster-Whisper; terminal shows “User: …”.
3. **Phase 3** – ingest script, ChromaDB + RAG, Ollama; terminal shows “Agent: …”.
4. **Phase 4** – Piper TTS, PCM→mulaw, `send_media`; caller hears the answer.
5. **Phase 5** – Async/threaded “listen while speaking”, clear + cancel on user speech during `speaking`.

Each phase can be verified before moving to the next (e.g. Phase 2 without RAG, Phase 4 with a fixed string instead of LLM).