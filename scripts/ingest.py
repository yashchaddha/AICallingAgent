#!/usr/bin/env python3
"""
Ingest PDFs and text from data/knowledge/ into ChromaDB.
Load -> split (RecursiveCharacterTextSplitter) -> embed -> persist to data/chroma/.
"""
import argparse
import logging
import os
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Project root = parent of scripts/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_KNOWLEDGE = PROJECT_ROOT / "data" / "knowledge"
DEFAULT_CHROMA = PROJECT_ROOT / "data" / "chroma"
COLLECTION_NAME = "knowledge"


def main() -> None:
    ap = argparse.ArgumentParser(description="Ingest documents into ChromaDB")
    ap.add_argument("--path", type=Path, default=DEFAULT_KNOWLEDGE, help="Directory with PDFs/txt")
    ap.add_argument("--chroma", type=Path, default=None, help="ChromaDB persist directory (default: data/chroma or CHROMA_PERSIST_DIR)")
    ap.add_argument("--chunk-size", type=int, default=500, help="RecursiveCharacterTextSplitter chunk size")
    ap.add_argument("--overlap", type=int, default=50, help="Chunk overlap")
    args = ap.parse_args()

    path = args.path.resolve()
    chroma_path = (args.chroma or os.environ.get("CHROMA_PERSIST_DIR") or DEFAULT_CHROMA)
    if not isinstance(chroma_path, Path):
        chroma_path = Path(chroma_path)
    chroma_path = chroma_path.resolve()
    chroma_path.mkdir(parents=True, exist_ok=True)
    path.mkdir(parents=True, exist_ok=True)

    from langchain_community.document_loaders import PyPDFLoader, TextLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_chroma import Chroma

    # Load docs: PDF and .txt
    loaders = []
    for ext, loader_cls in [(".pdf", PyPDFLoader), (".txt", TextLoader)]:
        for f in path.rglob(f"*{ext}"):
            if f.is_file():
                loaders.append(loader_cls(str(f)))
    if not loaders:
        logger.warning("No PDF or TXT files in %s", path)
        return

    docs = []
    for loader in loaders:
        try:
            docs.extend(loader.load())
        except Exception as e:
            logger.exception("Failed to load %s: %s", getattr(loader, "file_path", loader), e)

    if not docs:
        logger.warning("No documents loaded")
        return

    splitter = RecursiveCharacterTextSplitter(chunk_size=args.chunk_size, chunk_overlap=args.overlap)
    splits = splitter.split_documents(docs)
    logger.info("Split into %d chunks", len(splits))

    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(chroma_path),
    )
    vectorstore.add_documents(splits)
    logger.info("Persisted to %s collection=%s", chroma_path, COLLECTION_NAME)


if __name__ == "__main__":
    main()
