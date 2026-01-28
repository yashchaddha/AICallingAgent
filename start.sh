#!/bin/bash
# Quick start script for Voice AI Agent

set -e

cd "$(dirname "$0")"

# Activate venv if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  WARNING: Ollama is not running!"
    echo "   Start it with: ollama serve"
    echo "   Then pull a model: ollama pull llama3"
    echo ""
fi

# Check for Piper model
if [ -z "$PIPER_MODEL_PATH" ] && [ ! -f "data/piper_models/*.onnx" ]; then
    echo "⚠️  WARNING: No Piper TTS model found!"
    echo "   Download from: https://huggingface.co/rhasspy/piper-voices/tree/main/en"
    echo "   Place .onnx + .onnx.json in: data/piper_models/"
    echo "   OR set PIPER_MODEL_PATH in .env"
    echo ""
fi

echo "🚀 Starting server on http://0.0.0.0:8000"
echo "   WebSocket endpoint: ws://localhost:8000/ws"
echo ""
echo "📋 Next steps:"
echo "   1. Start ngrok: ngrok http 8000"
echo "   2. Update Twilio TwiML Bin with wss://<ngrok-host>/ws"
echo "   3. Call your Twilio number!"
echo ""

uvicorn src.main:app --host 0.0.0.0 --port 8000
