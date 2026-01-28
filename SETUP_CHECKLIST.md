# Setup Checklist - What You Need

## ✅ Already Done
- [x] Project structure created
- [x] Environment file (.env) created
- [x] All code implemented

## 🔧 Required Setup (Do These Now)

### 1. Install Dependencies
```bash
cd "/Users/yash/Desktop/AI Projects/Voice AI Agent"
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Install & Start Ollama
**Ollama is NOT currently running!**

Download from: https://ollama.ai/download

Then:
```bash
# Start Ollama (runs in background)
ollama serve

# In another terminal, pull a model:
ollama pull llama3
# OR
ollama pull mistral
```

Update `.env` if you use a different model:
```
OLLAMA_MODEL=mistral
```

### 3. Download Piper TTS Model
**No Piper model found!**

You need a 16kHz English voice model. Options:

**Option A: Download from Hugging Face**
```bash
# Go to: https://huggingface.co/rhasspy/piper-voices/tree/main/en
# Download a 16kHz model (e.g., en_US-lessac-medium.onnx + .onnx.json)
# Place both files in: data/piper_models/
```

**Option B: Use piper-tts CLI to download**
```bash
# After installing piper-tts, you may be able to download models
# Check: https://github.com/OHF-Voice/piper1-gpl
```

**Option C: Set PIPER_MODEL_PATH in .env**
```
PIPER_MODEL_PATH=/path/to/your/model.onnx
```

### 4. (Optional) Ingest Knowledge Base
If you want the agent to answer from documents:

```bash
# Place PDF or .txt files in data/knowledge/
# Then run:
python scripts/ingest.py
```

### 5. Start Ngrok (for Twilio)
```bash
# Install ngrok: https://ngrok.com/download
ngrok http 8000
```

Copy the HTTPS URL (e.g., `https://abc123.ngrok.io`) → use `wss://abc123.ngrok.io/ws` in Twilio.

### 6. Configure Twilio
1. Create a TwiML Bin with:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="wss://YOUR_NGROK_HOST/ws"/>
  </Connect>
</Response>
```

2. Point your Twilio phone number's "A Call Comes In" to this TwiML Bin.

## 🚀 Running the Server

Once all above is done:
```bash
source venv/bin/activate
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

## ⚠️ Current Status

- ❌ Ollama: NOT running
- ❌ Piper model: NOT found
- ✅ Code: Ready
- ✅ Dependencies: Can be installed
- ⚠️ ChromaDB: Will be created automatically when you ingest
