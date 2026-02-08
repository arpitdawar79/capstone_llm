"""Assignment 4: Local RAG with ChromaDB.

Implements:
- Ingestion logic
- Retrieval logic
- Simple answer synthesis from retrieved context

Usage:
  python rag_chroma.py ingest
  python rag_chroma.py query --q "What is the refund policy?" --k 3
  python rag_chroma.py demo
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from sklearn.feature_extraction.text import HashingVectorizer

BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "data" / "knowledge_base.txt"
DB_DIR = BASE_DIR / "chroma_store"
COLLECTION_NAME = "assignment4_docs"


class LocalHashEmbedding(EmbeddingFunction[Documents]):
    """Lightweight, deterministic embedding function that works offline."""

    def __init__(self, n_features: int = 512) -> None:
        self.vectorizer = HashingVectorizer(
            n_features=n_features,
            alternate_sign=False,
            norm="l2",
            ngram_range=(1, 2),
        )

    def __call__(self, input: Documents) -> Embeddings:
        matrix = self.vectorizer.transform(input)
        return matrix.toarray().tolist()


def chunk_text(text: str, max_chars: int = 420, overlap: int = 80) -> list[str]:
    """Split text into overlapping chunks for retrieval."""
    clean = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(start + max_chars, len(clean))
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = max(0, end - overlap)
    return chunks


def load_knowledge_chunks() -> list[str]:
    text = DATA_FILE.read_text(encoding="utf-8")
    return chunk_text(text)


def get_collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(DB_DIR))
    embedding_fn = LocalHashEmbedding()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
        metadata={"purpose": "assignment4_rag_demo"},
    )


def ingest() -> None:
    chunks = load_knowledge_chunks()
    collection = get_collection()

    # Keep idempotent for assignment reruns.
    existing = collection.count()
    if existing > 0:
        all_ids = collection.get(limit=existing).get("ids", [])
        if all_ids:
            collection.delete(ids=all_ids)

    ids = [f"chunk-{i}" for i in range(len(chunks))]
    metadatas = [{"source": "knowledge_base.txt", "chunk": i} for i in range(len(chunks))]

    collection.add(ids=ids, documents=chunks, metadatas=metadatas)

    print(f"Ingested {len(chunks)} chunks into '{COLLECTION_NAME}' at {DB_DIR}")


def retrieve(query: str, k: int = 3) -> dict:
    collection = get_collection()
    if collection.count() == 0:
        raise RuntimeError("Collection is empty. Run ingest first.")

    result = collection.query(query_texts=[query], n_results=k)

    docs = result.get("documents", [[]])[0]
    metas = result.get("metadatas", [[]])[0]
    dists = result.get("distances", [[]])[0]

    return {
        "query": query,
        "results": [
            {"document": d, "metadata": m, "distance": dist}
            for d, m, dist in zip(docs, metas, dists)
        ],
    }


def synthesize_answer(query: str, retrieved_docs: Iterable[str]) -> str:
    """Simple grounded response using retrieved context only."""
    context = "\n\n".join(retrieved_docs)
    return (
        f"Question: {query}\n"
        "Grounded Answer:\n"
        "Based on retrieved knowledge base passages, here is the answer:\n"
        f"{context[:700]}"
    )


def run_query(query: str, k: int = 3) -> None:
    payload = retrieve(query=query, k=k)
    docs = [item["document"] for item in payload["results"]]
    answer = synthesize_answer(query=query, retrieved_docs=docs)

    print("\nTop Retrievals:")
    print(json.dumps(payload, indent=2))
    print("\nFinal Response:")
    print(answer)


def run_demo() -> None:
    sample_queries = [
        "What is the refund policy and deadline?",
        "How quickly are enterprise support tickets answered?",
        "What security controls are listed for the platform?",
    ]

    for q in sample_queries:
        print("\n" + "=" * 80)
        run_query(q, k=3)


def main() -> None:
    parser = argparse.ArgumentParser(description="Local RAG with ChromaDB")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ingest", help="Ingest local data into ChromaDB")

    query_p = sub.add_parser("query", help="Query the vector DB")
    query_p.add_argument("--q", required=True, help="Question to ask")
    query_p.add_argument("--k", type=int, default=3, help="Top-k retrieval")

    sub.add_parser("demo", help="Run sample queries")

    args = parser.parse_args()

    if args.command == "ingest":
        ingest()
    elif args.command == "query":
        run_query(query=args.q, k=args.k)
    elif args.command == "demo":
        run_demo()


if __name__ == "__main__":
    main()
