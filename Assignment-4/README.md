# Assignment 4 - RAG + Vector DB Implementation

## Objective
Create a small local RAG system with a vector DB.

## Stack
- Vector DB: ChromaDB (local persistent store)
- Embeddings: Local `HashingVectorizer`-based embedding function (offline)
- Language: Python

## Deliverables
- Ingestion logic: `rag_chroma.py` (`ingest` command)
- Retrieval logic: `rag_chroma.py` (`query` command)
- Sample queries + outputs: `sample-queries-and-outputs.md`

## Files
- `rag_chroma.py`
- `data/knowledge_base.txt`
- `sample-queries-and-outputs.md`
- `requirements.txt`

## Setup and Run
```bash
cd Assignment-4
pip install -r requirements.txt
python rag_chroma.py ingest
python rag_chroma.py query --q "What is the refund policy and deadline?" --k 3
python rag_chroma.py demo
```

## Short Explanation of Flow
1. **Ingestion**: Load `knowledge_base.txt`, split into overlapping chunks, embed each chunk, and store in ChromaDB.
2. **Retrieval**: Embed the user query, run similarity search (`top-k`) in ChromaDB, and fetch best matching chunks.
3. **Response**: Build a grounded response from retrieved chunks (no external knowledge).

This ensures responses are tied to stored documents and demonstrates practical RAG behavior.
