# Voice AI Agent – Setup

One-page setup: Twilio number, TwiML Bin, Ngrok, env vars, ingest, and server.

## Prerequisites

- Python 3.10+
- [Ollama](https://ollama.ai) installed and running (e.g. `ollama run llama3`)
- [Ngrok](https://ngrok.com/download) installed
- A Twilio account and a phone number

## 1. Project setup

```bash
cd "Voice AI Agent"
python -m venv venv
source venv/bin/activate   # or venv\Scripts\activate on Windows
pip install -r requirements.txt
```

## 2. Knowledge base (optional but recommended)

Place PDF and `.txt` files in `data/knowledge/`, then run:

```bash
python scripts/ingest.py
```

Default paths: `--path data/knowledge`, `--chroma data/chroma`.

## 3. Piper TTS model

Set `PIPER_MODEL_PATH` to a Piper `.onnx` model (with its `.onnx.json`), or put a model in `data/piper_models/`.  
Example 16kHz English models: [Hugging Face – rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main).

## 4. Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_URL` | `http://localhost:11434` | Ollama API base URL |
| `OLLAMA_MODEL` | `llama3` | Model name for generation |
| `PIPER_MODEL_PATH` | (see above) | Path to Piper voice `.onnx` |
| `CHROMA_PERSIST_DIR` | `data/chroma` | ChromaDB persistence path (used by ingest and RAG) |

## 5. Start the app

```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

## 6. Expose with Ngrok

In another terminal:

```bash
ngrok http 8000
```

Copy the **HTTPS** URL (e.g. `https://abc123.ngrok.io`) and use `wss://abc123.ngrok.io/ws` in TwiML.

## 7. Twilio – TwiML Bin (bidirectional stream)

1. In [Twilio Console → TwiML Bins](https://console.twilio.com/us1/develop/twiml-bins), create a new Bin.
2. Set the body to (replace with your Ngrok host):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="wss://YOUR_NGROK_HOST/ws"/>
  </Connect>
</Response>
```

3. Save and copy the Bin’s URL or name.

## 8. Twilio – Phone number

1. Go to [Phone Numbers → Manage → Active Numbers](https://console.twilio.com/us1/develop/phone-numbers/manage/incoming).
2. Select your number.
3. Under **A Call Comes In**, set to **TwiML Bin** and choose the Bin from step 7.
4. Save.

## 9. Test

Call your Twilio number. You should hear the agent’s answers (after STT, RAG, and TTS run). Speak, wait for silence; the agent replies using the knowledge base and Ollama. During playback, speaking again triggers barge-in (clear + cancel TTS).

## Run order summary

1. Ingest once: `python scripts/ingest.py`
2. Start Ollama: `ollama run llama3` (or your model)
3. Start the app: `uvicorn src.main:app --host 0.0.0.0 --port 8000`
4. Start Ngrok: `ngrok http 8000`
5. Point the Twilio number’s “A Call Comes In” to the TwiML Bin with `wss://<ngrok-host>/ws`.
