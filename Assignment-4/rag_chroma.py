"""Assignment 4: Enhanced Local RAG with ChromaDB.

Implements:
- Smart sentence-aware chunking with semantic boundaries
- Hybrid retrieval (vector + keyword BM25)
- Cited answer synthesis with confidence scores
- Retrieval evaluation metrics
- Configurable via environment variables
- Text cleaning and normalization

Usage:
  python rag_chroma.py ingest
  python rag_chroma.py query --q "What is the refund policy?" --k 3
  python rag_chroma.py query --q "refund policy" --k 5 --threshold 0.3
  python rag_chroma.py evaluate
  python rag_chroma.py clean-data  # Preview cleaned data
  python rag_chroma.py demo
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import os
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import HashingVectorizer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Configuration
BASE_DIR = Path(__file__).parent
DATA_FILE = Path(os.getenv("RAG_DATA_FILE", BASE_DIR / "data" / "knowledge_base.txt"))
DB_DIR = Path(os.getenv("RAG_DB_DIR", BASE_DIR / "chroma_store"))
COLLECTION_NAME = os.getenv("RAG_COLLECTION", "assignment4_docs")
DEFAULT_CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "400"))
DEFAULT_OVERLAP = int(os.getenv("RAG_OVERLAP", "50"))
DEFAULT_K = int(os.getenv("RAG_TOP_K", "5"))
RELEVANCE_THRESHOLD = float(os.getenv("RAG_THRESHOLD", "0.15"))

# Common stopwords for optional filtering
STOPWORDS = {
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from', 'has', 'he',
    'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the', 'to', 'was', 'will', 'with'
}


class TextCleaner:
    """Text cleaning and normalization utilities for RAG preprocessing."""
    
    # Common contractions mapping
    CONTRACTIONS = {
        "won't": "will not", "can't": "cannot", "n't": " not",
        "'re": " are", "'ve": " have", "'ll": " will",
        "'d": " would", "'m": " am",
    }
    
    def __init__(
        self,
        lowercase: bool = False,
        remove_extra_whitespace: bool = True,
        normalize_unicode: bool = True,
        fix_common_misspellings: bool = True,
        remove_html: bool = True,
        expand_contractions: bool = True,
        remove_urls: bool = True,
        remove_emails: bool = False,
    ):
        self.lowercase = lowercase
        self.remove_extra_whitespace = remove_extra_whitespace
        self.normalize_unicode = normalize_unicode
        self.fix_common_misspellings = fix_common_misspellings
        self.remove_html = remove_html
        self.expand_contractions = expand_contractions
        self.remove_urls = remove_urls
        self.remove_emails = remove_emails
    
    def clean(self, text: str) -> str:
        """Apply all configured cleaning steps."""
        if not text or not isinstance(text, str):
            return ""
        
        # Unicode normalization
        if self.normalize_unicode:
            text = unicodedata.normalize('NFKC', text)
        
        # Remove HTML entities and tags
        if self.remove_html:
            text = html.unescape(text)
            text = re.sub(r'<[^>]+>', '', text)
        
        # Expand contractions
        if self.expand_contractions:
            text = self._expand_contractions(text)
        
        # Remove URLs
        if self.remove_urls:
            text = re.sub(r'https?://\S+|www\.\S+', '', text)
        
        # Remove emails
        if self.remove_emails:
            text = re.sub(r'\S+@\S+', '', text)
        
        # Fix common misspellings
        if self.fix_common_misspellings:
            text = self._fix_misspellings(text)
        
        # Normalize whitespace
        if self.remove_extra_whitespace:
            # Replace multiple whitespace with single space
            text = re.sub(r'\s+', ' ', text)
            # Remove tabs, non-breaking spaces
            text = re.sub(r'[\t\xa0]', ' ', text)
        
        # Strip leading/trailing whitespace
        text = text.strip()
        
        # Optional lowercase
        if self.lowercase:
            text = text.lower()
        
        return text
    
    def _expand_contractions(self, text: str) -> str:
        """Expand common English contractions."""
        for contraction, expansion in self.CONTRACTIONS.items():
            text = text.replace(contraction, expansion)
        return text
    
    def _fix_misspellings(self, text: str) -> str:
        """Fix common misspellings and typos."""
        # Common patterns
        fixes = [
            (r'\b(teh)\b', 'the'),
            (r'\b(occured)\b', 'occurred'),
            (r'\b(seperate)\b', 'separate'),
            (r'\b(recieve)\b', 'receive'),
            (r'\b(occuring)\b', 'occurring'),
        ]
        for pattern, replacement in fixes:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        return text
    
    def clean_query(self, query: str) -> str:
        """Clean user query - less aggressive than document cleaning."""
        if not query:
            return ""
        
        # Unicode normalization
        query = unicodedata.normalize('NFKC', query)
        
        # Remove excessive punctuation (keep question marks, periods)
        query = re.sub(r'[!]{2,}', '!', query)
        query = re.sub(r'[?]{2,}', '?', query)
        query = re.sub(r'[.]{3,}', '...', query)
        
        # Clean whitespace
        query = re.sub(r'\s+', ' ', query).strip()
        
        return query
    
    def remove_stopwords(self, text: str) -> str:
        """Remove common stopwords (optional preprocessing)."""
        words = text.split()
        filtered = [w for w in words if w.lower() not in STOPWORDS]
        return ' '.join(filtered)


# Default cleaner instances
DOC_CLEANER = TextCleaner(
    lowercase=False,  # Keep case for proper nouns
    remove_extra_whitespace=True,
    normalize_unicode=True,
    fix_common_misspellings=True,
    remove_html=True,
    expand_contractions=True,
    remove_urls=True,
)

QUERY_CLEANER = TextCleaner(
    lowercase=False,  # Preserve case for entity recognition
    remove_extra_whitespace=True,
    normalize_unicode=True,
    fix_common_misspellings=True,
    remove_html=False,
    expand_contractions=True,
    remove_urls=True,
)


@dataclass
class RetrievedChunk:
    """A retrieved document chunk with metadata."""
    document: str
    metadata: dict
    vector_score: float
    keyword_score: float = 0.0
    combined_score: float = 0.0
    rank: int = 0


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


def chunk_text_semantic(text: str, max_chars: int = 400, overlap: int = 50, cleaner: Optional[TextCleaner] = None) -> list[str]:
    """Split text into overlapping chunks at sentence boundaries.
    
    Uses sentence-aware splitting to avoid cutting mid-sentence when possible.
    Optionally applies text cleaning before chunking.
    """
    # Apply cleaning if provided
    if cleaner:
        text = cleaner.clean(text)
    
    # Clean and normalize paragraphs
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    
    chunks: list[str] = []
    current_chunk = ""
    
    for paragraph in paragraphs:
        # Split paragraph into sentences (basic regex)
        sentences = re.split(r'(?<=[.!?])\s+', paragraph)
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
                
            # If adding this sentence would exceed max_chars
            if current_chunk and len(current_chunk) + len(sentence) + 1 > max_chars:
                # Save current chunk
                chunks.append(current_chunk.strip())
                
                # Start new chunk with overlap
                # Take last `overlap` characters from previous chunk as context
                overlap_text = current_chunk[-overlap:] if len(current_chunk) > overlap else current_chunk
                current_chunk = overlap_text + " " + sentence if overlap_text else sentence
            else:
                current_chunk = (current_chunk + " " + sentence).strip() if current_chunk else sentence
        
        # Add paragraph break in chunk
        if current_chunk:
            current_chunk += "\n"
    
    # Don't forget the last chunk
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    return chunks


def chunk_text(text: str, max_chars: int = 420, overlap: int = 80) -> list[str]:
    """Fallback character-based chunking for edge cases."""
    clean = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(start + max_chars, len(clean))
        # Try to end at a sentence boundary
        if end < len(clean):
            # Look for sentence ending punctuation within last 50 chars
            for i in range(min(50, end - start)):
                if clean[end - i - 1] in '.!?' and end - i < len(clean):
                    end = end - i
                    break
        chunks.append(clean[start:end].strip())
        if end >= len(clean):
            break
        start = max(0, end - overlap)
    return [c for c in chunks if c]


def load_and_clean_knowledge_base(data_file: Path) -> Tuple[str, dict]:
    """Load knowledge base and return cleaned text with statistics.
    
    Returns:
        Tuple of (cleaned_text, cleaning_stats)
    """
    raw_text = data_file.read_text(encoding="utf-8")
    
    # Track statistics
    original_length = len(raw_text)
    original_lines = len(raw_text.splitlines())
    
    # Apply cleaning
    cleaned_text = DOC_CLEANER.clean(raw_text)
    
    cleaned_length = len(cleaned_text)
    cleaned_lines = len(cleaned_text.splitlines())
    
    stats = {
        "original_chars": original_length,
        "cleaned_chars": cleaned_length,
        "chars_removed": original_length - cleaned_length,
        "original_lines": original_lines,
        "cleaned_lines": cleaned_lines,
        "compression_ratio": round(cleaned_length / original_length, 3) if original_length > 0 else 0,
    }
    
    logger.info(f"Data cleaning stats: {stats['chars_removed']} chars removed, "
                f"compression ratio: {stats['compression_ratio']}")
    
    return cleaned_text, stats


def preview_cleaned_data() -> None:
    """Preview the cleaned knowledge base data."""
    raw_text = DATA_FILE.read_text(encoding="utf-8")
    cleaned_text, stats = load_and_clean_knowledge_base(DATA_FILE)
    
    print("\n" + "=" * 80)
    print("DATA CLEANING PREVIEW")
    print("=" * 80)
    print(f"\nCleaning Statistics:")
    print(json.dumps(stats, indent=2))
    
    print(f"\n--- RAW TEXT (first 500 chars) ---")
    print(raw_text[:500])
    
    print(f"\n--- CLEANED TEXT (first 500 chars) ---")
    print(cleaned_text[:500])
    
    print("\n" + "=" * 80)


def load_knowledge_chunks() -> list[str]:
    """Load, clean, and chunk the knowledge base using semantic chunking."""
    cleaned_text, stats = load_and_clean_knowledge_base(DATA_FILE)
    chunks = chunk_text_semantic(
        cleaned_text, 
        max_chars=DEFAULT_CHUNK_SIZE, 
        overlap=DEFAULT_OVERLAP,
        cleaner=None  # Already cleaned
    )
    logger.info(f"Loaded {len(chunks)} semantic chunks from {DATA_FILE}")
    
    # Add cleaning stats to first chunk's metadata (stored separately)
    return chunks, stats


def get_collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(DB_DIR))
    embedding_fn = LocalHashEmbedding()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
        metadata={"purpose": "assignment4_rag_demo"},
    )


def ingest() -> None:
    """Ingest documents into ChromaDB with metadata."""
    chunks, cleaning_stats = load_knowledge_chunks()
    if not chunks:
        raise ValueError("No chunks to ingest")
    
    collection = get_collection()

    # Keep idempotent for reruns
    existing = collection.count()
    if existing > 0:
        logger.info(f"Clearing {existing} existing documents")
        all_ids = collection.get(limit=existing).get("ids", [])
        if all_ids:
            collection.delete(ids=all_ids)

    ids = [f"chunk-{i}" for i in range(len(chunks))]
    # Token count estimation (rough)
    token_counts = [len(chunk.split()) for chunk in chunks]
    metadatas = [
        {
            "source": str(DATA_FILE),
            "chunk_index": i,
            "total_chunks": len(chunks),
            "estimated_tokens": tokens,
            "char_length": len(chunk),
            "cleaning_compression_ratio": cleaning_stats.get("compression_ratio"),
        }
        for i, (chunk, tokens) in enumerate(zip(chunks, token_counts))
    ]

    collection.add(ids=ids, documents=chunks, metadatas=metadatas)

    logger.info(f"Ingested {len(chunks)} chunks into '{COLLECTION_NAME}' at {DB_DIR}")
    logger.info(f"Total estimated tokens: {sum(token_counts)}")
    logger.info(f"Cleaning removed {cleaning_stats.get('chars_removed', 0)} characters")


def hybrid_retrieve(
    query: str, 
    k: int = 5, 
    vector_weight: float = 0.7,
    keyword_weight: float = 0.3,
    clean_query: bool = True,
) -> List[RetrievedChunk]:
    """Hybrid retrieval combining vector similarity and keyword BM25.
    
    Args:
        query: The search query
        k: Number of results to return
        vector_weight: Weight for vector similarity (0-1)
        keyword_weight: Weight for keyword BM25 (0-1)
        clean_query: Whether to clean/normalize the query before retrieval
    
    Returns:
        List of RetrievedChunk objects ranked by combined score
    """
    # Clean query before retrieval
    if clean_query:
        original_query = query
        query = QUERY_CLEANER.clean_query(query)
        if query != original_query:
            logger.info(f"Query cleaned: '{original_query}' -> '{query}'")
    
    collection = get_collection()
    if collection.count() == 0:
        raise RuntimeError("Collection is empty. Run ingest first.")

    # Vector retrieval (get more for fusion)
    vector_k = min(k * 2, collection.count())
    vector_result = collection.query(query_texts=[query], n_results=vector_k)

    docs = vector_result.get("documents", [[]])[0]
    metas = vector_result.get("metadatas", [[]])[0]
    dists = vector_result.get("distances", [[]])[0]

    # ChromaDB returns L2 distances - convert to similarity scores
    # Normalize distances to 0-1 range (assuming max reasonable distance is 2.0)
    vector_scores = [max(0, 1 - (d / 2.0)) for d in dists]

    # Build BM25 index for keyword search
    tokenized_docs = [d.lower().split() for d in docs]
    bm25 = BM25Okapi(tokenized_docs)
    tokenized_query = query.lower().split()
    keyword_scores = bm25.get_scores(tokenized_query)
    
    # Normalize keyword scores to 0-1
    max_kw = max(keyword_scores) if max(keyword_scores) > 0 else 1
    keyword_scores = [s / max_kw for s in keyword_scores]

    # Combine scores
    chunks: List[RetrievedChunk] = []
    for i, (doc, meta, v_score, kw_score) in enumerate(zip(docs, metas, vector_scores, keyword_scores)):
        combined = (vector_weight * v_score) + (keyword_weight * kw_score)
        chunks.append(RetrievedChunk(
            document=doc,
            metadata=meta,
            vector_score=v_score,
            keyword_score=kw_score,
            combined_score=combined,
        ))

    # Re-rank by combined score
    chunks.sort(key=lambda x: x.combined_score, reverse=True)
    
    # Assign ranks and return top-k
    for i, chunk in enumerate(chunks[:k]):
        chunk.rank = i + 1
    
    return chunks[:k]


def retrieve(query: str, k: int = 3) -> dict:
    """Legacy retrieval - now uses hybrid retrieve."""
    chunks = hybrid_retrieve(query, k=k, vector_weight=1.0, keyword_weight=0.0)
    
    return {
        "query": query,
        "results": [
            {
                "document": c.document,
                "metadata": c.metadata,
                "score": c.vector_score,
            }
            for c in chunks
        ],
    }


def filter_by_relevance(
    chunks: List[RetrievedChunk], 
    threshold: float = RELEVANCE_THRESHOLD
) -> List[RetrievedChunk]:
    """Filter chunks below relevance threshold."""
    filtered = [c for c in chunks if c.combined_score >= threshold]
    if not filtered:
        logger.warning(f"No chunks above threshold {threshold}, returning top result")
        return chunks[:1]
    return filtered


def synthesize_answer(
    query: str, 
    retrieved_chunks: List[RetrievedChunk],
    include_citations: bool = True
) -> str:
    """Synthesize a grounded answer with citations and confidence indicators."""
    if not retrieved_chunks:
        return f"Question: {query}\n\nNo relevant information found in the knowledge base."
    
    # Build context with citations
    context_parts = []
    sources = []
    
    for i, chunk in enumerate(retrieved_chunks, 1):
        if include_citations:
            context_parts.append(f"[{i}] {chunk.document}")
            sources.append(
                f"[{i}] Chunk {chunk.metadata.get('chunk_index', '?')}, "
                f"relevance: {chunk.combined_score:.2f}"
            )
        else:
            context_parts.append(chunk.document)
    
    context = "\n\n".join(context_parts)
    avg_confidence = sum(c.combined_score for c in retrieved_chunks) / len(retrieved_chunks)
    
    answer = (
        f"Question: {query}\n\n"
        f"Grounded Answer:\n"
        f"Based on the retrieved knowledge base passages:\n\n"
        f"{context}\n"
    )
    
    if include_citations and sources:
        answer += f"\nSources:\n" + "\n".join(sources)
    
    answer += f"\n\nConfidence Score: {avg_confidence:.2f}"
    
    return answer


def run_query(
    query: str, 
    k: int = DEFAULT_K, 
    threshold: float = RELEVANCE_THRESHOLD,
    hybrid: bool = True
) -> None:
    """Execute a query with optional hybrid retrieval and filtering."""
    if hybrid:
        chunks = hybrid_retrieve(query, k=k)
    else:
        chunks = hybrid_retrieve(query, k=k, vector_weight=1.0, keyword_weight=0.0)
    
    # Filter by relevance
    filtered = filter_by_relevance(chunks, threshold=threshold)
    
    # Prepare output
    output = {
        "query": query,
        "retrieval_config": {
            "top_k": k,
            "threshold": threshold,
            "hybrid": hybrid,
        },
        "retrieved": [
            {
                "rank": c.rank,
                "document_preview": c.document[:150] + "..." if len(c.document) > 150 else c.document,
                "vector_score": round(c.vector_score, 3),
                "keyword_score": round(c.keyword_score, 3),
                "combined_score": round(c.combined_score, 3),
            }
            for c in filtered
        ],
    }

    answer = synthesize_answer(query=query, retrieved_chunks=filtered)

    print("\n" + "=" * 80)
    print(json.dumps(output, indent=2))
    print("\n" + "-" * 40)
    print(answer)
    print("=" * 80)


def evaluate_retrieval() -> dict:
    """Evaluate retrieval quality with test queries."""
    test_cases = [
        {
            "query": "What is the refund policy and deadline?",
            "expected_keywords": ["refund", "14", "days"],
        },
        {
            "query": "How quickly are enterprise support tickets answered?",
            "expected_keywords": ["enterprise", "support", "1-hour", "critical"],
        },
        {
            "query": "What security controls are listed for the platform?",
            "expected_keywords": ["SSO", "SAML", "encryption", "audit"],
        },
        {
            "query": "data retention logs",
            "expected_keywords": ["retention", "logs", "days"],
        },
        {
            "query": "cancel subscription process",
            "expected_keywords": ["cancel", "billing", "renewal"],
        },
    ]
    
    results = []
    total_precision = 0
    
    for case in test_cases:
        chunks = hybrid_retrieve(case["query"], k=3)
        
        # Check if expected keywords appear in top results
        all_text = " ".join([c.document.lower() for c in chunks])
        matches = sum(1 for kw in case["expected_keywords"] if kw.lower() in all_text)
        precision = matches / len(case["expected_keywords"])
        total_precision += precision
        
        results.append({
            "query": case["query"],
            "precision": round(precision, 2),
            "keywords_found": matches,
            "total_keywords": len(case["expected_keywords"]),
            "top_scores": [round(c.combined_score, 3) for c in chunks[:3]],
        })
    
    avg_precision = total_precision / len(test_cases)
    
    summary = {
        "evaluation_results": results,
        "average_precision": round(avg_precision, 3),
        "total_queries": len(test_cases),
    }
    
    print("\n" + "=" * 80)
    print("RETRIEVAL EVALUATION RESULTS")
    print("=" * 80)
    print(json.dumps(summary, indent=2))
    print("=" * 80)
    
    return summary


def run_demo() -> None:
    sample_queries = [
        "What is the refund policy and deadline?",
        "How quickly are enterprise support tickets answered?",
        "What security controls are listed for the platform?",
        "data retention policy for different plans",
        "how do I cancel my subscription?",
    ]

    for q in sample_queries:
        run_query(q, k=3, threshold=0.1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Enhanced Local RAG with ChromaDB")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ingest", help="Ingest local data into ChromaDB")

    clean_p = sub.add_parser("clean-data", help="Preview cleaned knowledge base data")

    query_p = sub.add_parser("query", help="Query the vector DB")
    query_p.add_argument("--q", required=True, help="Question to ask")
    query_p.add_argument("--k", type=int, default=DEFAULT_K, help="Top-k retrieval")
    query_p.add_argument("--threshold", type=float, default=RELEVANCE_THRESHOLD, 
                        help="Minimum relevance score (0-1)")
    query_p.add_argument("--no-hybrid", action="store_true", 
                        help="Use vector-only retrieval (no keyword BM25)")

    sub.add_parser("evaluate", help="Run retrieval evaluation on test queries")
    sub.add_parser("demo", help="Run sample queries")

    args = parser.parse_args()

    try:
        if args.command == "ingest":
            ingest()
        elif args.command == "clean-data":
            preview_cleaned_data()
        elif args.command == "query":
            run_query(query=args.q, k=args.k, threshold=args.threshold, 
                     hybrid=not args.no_hybrid)
        elif args.command == "evaluate":
            evaluate_retrieval()
        elif args.command == "demo":
            run_demo()
    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
