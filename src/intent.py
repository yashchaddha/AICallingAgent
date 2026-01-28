"""
Intent routing: classify user input as Flowrated-related (RAG) vs general conversation (chat).
Flowrated questions (company, products, pricing, etc.) -> RAG. Everything else -> conversational chat.
"""
import re
from typing import Literal

Intent = Literal["flowrated", "general"]

# Keywords/phrases that indicate the user is asking about Flowrated, company, or products -> use RAG
FLOWRATED_INDICATORS = [
    "flowrated",
    "flow rate",
    "your company",
    "your products",
    "your product",
    "what do you sell",
    "what do you offer",
    "tell me about",
    "products",
    "product",
    "pricing",
    "price",
    "cost",
    "how much",
    "features",
    "specifications",
    "brochure",
    "catalog",
    "demo",
    "contact",
    "website",
    "where are you",
    "what is flowrated",
    "who is flowrated",
]


def classify_intent(text: str) -> Intent:
    """
    Classify user message as flowrated (use RAG) or general (conversational chat).
    Flowrated -> RAG with knowledge base; general -> friendly sales agent chat.
    """
    if not text or not text.strip():
        return "general"
    lower = text.strip().lower()
    for phrase in FLOWRATED_INDICATORS:
        if phrase in lower:
            return "flowrated"
    # Explicit question about company/product-like topics
    if re.search(r"\b(what|which|how|tell me)\s+(do you|does flowrated|are your)\b", lower):
        return "flowrated"
    if re.search(r"\b(products?|pricing|features?|offer)\b", lower):
        return "flowrated"
    return "general"
