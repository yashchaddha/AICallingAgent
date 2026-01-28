"""
Intent routing: classify user input as greeting/chitchat vs support question.
Greetings get conversational replies; support questions go to RAG + strict-context LLM.
"""
import re
from typing import Literal

Intent = Literal["greeting", "support"]

# Normalized patterns that indicate greeting/small talk (lowercased, one phrase per item)
GREETING_PATTERNS = [
    r"^\s*(hi|hello|hey|howdy|hiya)\s*[!.]?\s*$",
    r"^\s*(good\s+)?(morning|afternoon|evening)\s*[!.]?\s*$",
    r"^\s*how\s+are\s+you\s*\??\s*$",
    r"^\s*how('re|\s+are)\s+you\s+doing\s*\??\s*$",
    r"^\s*what('s|\s+is)\s+up\s*\??\s*$",
    r"^\s*how('s|\s+is)\s+it\s+going\s*\??\s*$",
    r"^\s*(hey\s+)?there\s*[!.]?\s*$",
    r"^\s*(thanks|thank\s+you)\s*[!.]?\s*$",
    r"^\s*(bye|goodbye|good\s+bye)\s*[!.]?\s*$",
    r"^\s*nice\s+to\s+(meet|talk\s+to)\s+you\s*[!.]?\s*$",
    r"^\s*how\s+can\s+i\s+help\s*\??\s*$",  # sometimes said as greeting
    r"^\s*yes\s*[!.]?\s*$",
    r"^\s*no\s*[!.]?\s*$",
    r"^\s*(ok|okay)\s*[!.]?\s*$",
    r"^\s*good\s*[!.]?\s*$",
    r"^\s*great\s*[!.]?\s*$",
    r"^\s*sure\s*[!.]?\s*$",
]

def classify_intent(text: str) -> Intent:
    """
    Classify user message as greeting/chitchat or support question.
    Greeting -> conversational reply; support -> RAG + context-only reply.
    """
    if not text or not text.strip():
        return "support"
    t = text.strip()
    lower = t.lower()
    # Very short + only greetings/social words -> greeting
    if len(t.split()) <= 4:
        for pat in GREETING_PATTERNS:
            if re.match(pat, lower):
                return "greeting"
        if re.match(r"^(hi|hello|hey|howdy)\b", lower) or re.match(
            r"^(how\s+are\s+you|what'?s\s+up|how'?s\s+it\s+going)\b", lower
        ):
            return "greeting"
    # Longer messages that start with greeting then question -> support
    if re.match(r"^(hi|hello|hey)\s*[,.]?\s*.+\?", lower):
        return "support"
    # Explicit question patterns -> support
    if re.search(r"\b(how\s+do\s+i|how\s+can\s+i|what\s+is\s+the|where\s+do\s+i|why\s+did|when\s+does)\b", lower):
        return "support"
    if re.search(r"\b(reset|password|account|policy|refund|order|help\s+with)\b", lower):
        return "support"
    # Short and looks like social opener
    if len(t.split()) <= 6 and not t.strip().endswith("?"):
        if any(
            w in lower
            for w in (
                "hello",
                "hi ",
                " hi",
                "hey",
                "how are you",
                "how's it going",
                "what's up",
                "good morning",
                "good afternoon",
                "good evening",
                "thanks",
                "thank you",
                "bye",
            )
        ):
            return "greeting"
    return "support"
