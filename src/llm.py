"""
LLM: Ollama client. POST to localhost:11434/api/generate.
Prompt: "Answer the question using only the following context. If the context does not contain the answer, say so. Context: … Question: …"
"""
import logging
import os

import httpx

logger = logging.getLogger(__name__)

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3")


def answer(question: str, context: list[str], *, model: str | None = None, base_url: str | None = None) -> str:
    """
    Generate answer using only the provided context.
    context: list of chunk strings from RAG.
    """
    model = model or OLLAMA_MODEL
    base_url = (base_url or OLLAMA_URL).rstrip("/")
    ctx = "\n\n".join(context) if context else "(No relevant context)"
    prompt = (
        "Answer the question using only the following context. "
        "If the context does not contain the answer, say so.\n\n"
        f"Context:\n{ctx}\n\nQuestion: {question}"
    )
    try:
        with httpx.Client(timeout=60.0) as client:
            r = client.post(
                f"{base_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False},
            )
            r.raise_for_status()
            out = r.json()
            return (out.get("response") or "").strip()
    except Exception as e:
        logger.exception("Ollama request failed: %s", e)
        return "I'm sorry, I couldn't generate an answer right now."


def chat(message: str, *, model: str | None = None, base_url: str | None = None) -> str:
    """
    Conversational reply for greetings and small talk. Brief, friendly, no RAG.
    """
    model = model or OLLAMA_MODEL
    base_url = (base_url or OLLAMA_URL).rstrip("/")
    prompt = (
        "You are a friendly phone support agent. The caller said something conversational "
        "(e.g. hello, how are you, thanks, bye). Reply in one or two short sentences. "
        "Be natural and warm. Do not use bullet points or long paragraphs.\n\n"
        f"Caller: {message}\n\nYour brief reply:"
    )
    try:
        with httpx.Client(timeout=30.0) as client:
            r = client.post(
                f"{base_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False},
            )
            r.raise_for_status()
            out = r.json()
            return (out.get("response") or "").strip()
    except Exception as e:
        logger.exception("Ollama chat failed: %s", e)
        return "I'm doing well, thanks! How can I help you today?"
