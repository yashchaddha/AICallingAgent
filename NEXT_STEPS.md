# Next Steps (Ollama + Piper Ready)

You have:
- Ollama running
- Piper model in place: `en_US-amy-medium.onnx` (auto-detected; TTS verified working)

## 1. Start the server

```bash
cd "/Users/yash/Desktop/AI Projects/Voice AI Agent"
source venv/bin/activate
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

Or use the start script:
```bash
./start.sh
```

Leave this terminal running. You should see: `Uvicorn running on http://0.0.0.0:8000`

---

## 2. Expose with Ngrok

In a **new terminal**:

```bash
ngrok http 8000
```

- Copy the **HTTPS** URL, e.g. `https://a1b2c3d4.ngrok-free.app`
- Your WebSocket URL is: `wss://a1b2c3d4.ngrok-free.app/ws`  
  (same host, path `/ws`, scheme `wss`)

---

## 3. Configure Twilio

### A. Create a TwiML Bin

1. Open: [Twilio Console → TwiML Bins](https://console.twilio.com/us1/develop/twiml-bins)
2. Click **Create new TwiML Bin**
3. **Friendly Name**: e.g. `Voice AI Stream`
4. **Body** — paste this and **replace `YOUR_NGROK_HOST`** with your ngrok host (e.g. `a1b2c3d4.ngrok-free.app`):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="wss://YOUR_NGROK_HOST/ws"/>
  </Connect>
</Response>
```

5. Save.

### B. Point your number to the bin

1. Open: [Phone Numbers → Manage → Active Numbers](https://console.twilio.com/us1/develop/phone-numbers/manage/incoming)
2. Click your Twilio number
3. Under **Voice Configuration → A Call Comes In**:
   - Set to **TwiML Bin**
   - Choose the bin you just created
4. Save.

---

## 4. Test

Call your Twilio number from your phone.

- Speak clearly and pause when you finish; the agent will reply using your knowledge base (if you ran ingest) and Ollama.
- You can interrupt while it’s speaking (barge-in).

---

## Optional: Add a knowledge base

If you haven’t yet:

1. Put PDF or `.txt` files in `data/knowledge/`
2. Run:
   ```bash
   python scripts/ingest.py
   ```

Then restart the server so RAG uses the new index.

---

## Quick checklist

- [ ] Server running (`uvicorn ...` or `./start.sh`)
- [ ] Ngrok running (`ngrok http 8000`)
- [ ] TwiML Bin created with `wss://<ngrok-host>/ws`
- [ ] Phone number set to use that TwiML Bin
- [ ] Call and test
