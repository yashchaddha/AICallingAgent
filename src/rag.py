"""
RAG: ChromaDB retrieval. Load collection from data/chroma, retrieve(question, k=3) -> list[str].
"""
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHROMA = PROJECT_ROOT / "data" / "chroma"
COLLECTION_NAME = "knowledge"

_store = None


def _get_store(chroma_dir: str | Path | None = None):
    global _store
    if _store is None:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        from langchain_chroma import Chroma
        path = os.environ.get("CHROMA_PERSIST_DIR") or str(chroma_dir or DEFAULT_CHROMA)
        embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        _store = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=path,
        )
    return _store


def retrieve(question: str, k: int = 3, chroma_dir: str | Path | None = None) -> list[str]:
    """Return top-k chunk texts for the question."""
    store = _get_store(chroma_dir)
    docs = store.similarity_search(question, k=k)
    return [d.page_content for d in docs]
