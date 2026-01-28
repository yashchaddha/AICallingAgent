# Quick Start Guide

## ✅ Current Status

- ✅ **Code**: All implemented and ready
- ✅ **Dependencies**: Installed in venv
- ✅ **Server**: Imports successfully
- ⚠️ **Ollama**: NOT running (needs to be started)
- ⚠️ **Piper TTS**: Model missing (needs to be downloaded)
- ⚠️ **ChromaDB**: Will be created automatically when you ingest

## 🚀 Quick Start (3 Steps)

### Step 1: Start Ollama

```bash
# Terminal 1: Start Ollama
ollama serve

# Terminal 2: Pull a model (choose one)
ollama pull llama3
# OR
ollama pull mistral
```

Verify it's running:
```bash
curl http://localhost:11434/api/tags
```

### Step 2: Download Piper TTS Model

**Option A: Manual Download (Recommended)**
1. Go to: https://huggingface.co/rhasspy/piper-voices/tree/main/en
2. Download a 16kHz English model (e.g., `en_US-lessac-medium.onnx` and its `.onnx.json`)
3. Place both files in: `data/piper_models/`

**Option B: Use pip install piper-tts and check their docs**

**Option C: Set in .env**
```bash
echo "PIPER_MODEL_PATH=/path/to/your/model.onnx" >> .env
```

### Step 3: Start the Server

```bash
# Make sure you're in the project directory
cd "/Users/yash/Desktop/AI Projects/Voice AI Agent"

# Activate venv
source venv/bin/activate

# Start server
./start.sh
# OR
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

## 📞 Twilio Setup (After Server is Running)

1. **Start Ngrok** (in another terminal):
   ```bash
   ngrok http 8000
   ```
   Copy the HTTPS URL (e.g., `https://abc123.ngrok.io`)

2. **Create TwiML Bin**:
   - Go to: https://console.twilio.com/us1/develop/twiml-bins
   - Create new bin with:
   ```xml
   <?xml version="1.0" encoding="UTF-8"?>
   <Response>
     <Connect>
       <Stream url="wss://YOUR_NGROK_HOST/ws"/>
     </Connect>
   </Response>
   ```
   Replace `YOUR_NGROK_HOST` with your ngrok host (e.g., `abc123.ngrok.io`)

3. **Configure Phone Number**:
   - Go to: https://console.twilio.com/us1/develop/phone-numbers/manage/incoming
   - Select your number
   - Set "A Call Comes In" → TwiML Bin → Select your bin

4. **Test**: Call your Twilio number!

## 📚 Optional: Add Knowledge Base

```bash
# Place PDF or .txt files in data/knowledge/
# Then run:
python scripts/ingest.py
```

## 🔧 Environment Variables (.env)

The `.env` file is already created. Edit it if needed:

```bash
# Default values (already set)
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3

# Uncomment and set if needed:
# PIPER_MODEL_PATH=/path/to/model.onnx
# CHROMA_PERSIST_DIR=data/chroma
```

## 🐛 Troubleshooting

**Server won't start?**
- Check: `source venv/bin/activate` is active
- Check: All dependencies installed: `pip install -r requirements.txt`

**Ollama connection failed?**
- Make sure `ollama serve` is running
- Check: `curl http://localhost:11434/api/tags`

**TTS error: "No Piper model found"?**
- Download a model to `data/piper_models/` or set `PIPER_MODEL_PATH` in `.env`

**No audio in call?**
- Check ngrok is running and TwiML Bin has correct `wss://` URL
- Check server logs for errors

## 📝 What You Need to Do

1. ✅ **Install dependencies** (already done if venv exists)
2. ⚠️ **Start Ollama** → `ollama serve` + `ollama pull llama3`
3. ⚠️ **Download Piper model** → Place in `data/piper_models/`
4. ⚠️ **Start server** → `./start.sh` or `uvicorn src.main:app --host 0.0.0.0 --port 8000`
5. ⚠️ **Setup Twilio** → Ngrok + TwiML Bin + Phone number config
6. ✅ **Test** → Call your number!
