# Assignment 4 - RAG + Vector DB Implementation

## Objective
Create a small local RAG system with a vector DB.

## Stack
- Vector DB: ChromaDB (local persistent store)
- Embeddings: Local `HashingVectorizer`-based embedding function (offline)
- Keyword Search: BM25 for hybrid retrieval
- Language: Python

## Features
- **Data Cleaning**: Text normalization, HTML removal, contraction expansion, typo correction, Unicode normalization
- **Semantic Chunking**: Sentence-aware text splitting with paragraph boundaries
- **Hybrid Retrieval**: Combines vector similarity + BM25 keyword search with configurable weights
- **Relevance Filtering**: Configurable threshold to filter low-quality matches
- **Cited Answers**: Responses include numbered citations and source references
- **Evaluation**: Built-in retrieval evaluation with precision metrics
- **Configurable**: Environment variables for all settings

## Files
- `rag_chroma.py` - Main implementation
- `data/knowledge_base.txt` - Source documents
- `sample-queries-and-outputs.md` - Example outputs
- `requirements.txt`

## Setup and Run
```bash
cd Assignment-4
pip install -r requirements.txt
python rag_chroma.py ingest

# Preview data cleaning effects
python rag_chroma.py clean-data

# Query with hybrid retrieval (default)
python rag_chroma.py query --q "What is the refund policy and deadline?" --k 3

# Query with relevance threshold
python rag_chroma.py query --q "refund policy" --k 5 --threshold 0.3

# Vector-only retrieval
python rag_chroma.py query --q "support SLA" --k 3 --no-hybrid

# Run evaluation
python rag_chroma.py evaluate

# Run demo queries
python rag_chroma.py demo
```

## Configuration (Environment Variables)
| Variable | Default | Description |
|----------|---------|-------------|
| `RAG_DATA_FILE` | `data/knowledge_base.txt` | Path to knowledge base |
| `RAG_DB_DIR` | `chroma_store` | ChromaDB storage path |
| `RAG_COLLECTION` | `assignment4_docs` | Collection name |
| `RAG_CHUNK_SIZE` | `400` | Max characters per chunk |
| `RAG_OVERLAP` | `50` | Overlap between chunks |
| `RAG_TOP_K` | `5` | Default number of results |
| `RAG_THRESHOLD` | `0.15` | Minimum relevance score |

## Data Cleaning Features
The `TextCleaner` class provides:
- **Unicode normalization** (NFKC form)
- **HTML entity decoding** and tag removal
- **Contraction expansion** (won't → will not, can't → cannot)
- **URL removal**
- **Common misspelling correction** (teh → the, occured → occurred)
- **Whitespace normalization** (tabs, multiple spaces, non-breaking spaces)
- **Query-specific cleaning** (excessive punctuation removal)

## Flow
1. **Data Cleaning**: Load and clean `knowledge_base.txt` with normalization, HTML removal, typo fixes
2. **Ingestion**: Split cleaned text into semantic chunks at sentence boundaries, embed and store in ChromaDB
3. **Retrieval**: Clean user query, then hybrid search (vector 70% + BM25 30%), filter by relevance threshold
4. **Response**: Build cited answer with source references and confidence score
5. **Evaluation**: Run test queries against expected keywords to compute precision@k

## Improvements Over Basic RAG
- Data cleaning removes noise and normalizes text before processing
- Sentence-aware chunking prevents cutting mid-sentence
- Hybrid retrieval improves keyword-heavy queries
- Relevance filtering removes low-quality matches
- Citations enable traceability to source chunks
- Built-in evaluation for retrieval quality measurement
