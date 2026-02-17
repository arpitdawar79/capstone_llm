# Assignment 7 - Capstone Mini Project (Real Estate)

## Project Name

HomeMatch AI - LLM-Powered Agent-Based Real Estate Recommendation System

## Objective Coverage

This project provides an end-to-end, runnable full stack implementation:

- Frontend: React (Vite) — ChatGPT-style conversational UI
- Backend: Python FastAPI with **OpenAI LLM** and **ChromaDB**
- Multi-agent orchestration: Intake → Matching → Advisory
- **Semantic search** using vector embeddings
- **LLM-powered** intent extraction, property scoring, and personalized recommendations

## Technology Stack

- **Frontend**: React, Vite, Lucide Icons
- **Backend**: FastAPI, Python 3.12+
- **LLM**: OpenAI GPT-4o-mini (configurable)
- **Vector Database**: ChromaDB with text-embedding-3-small
- **Data**: Seed-generated Indian real estate properties

## Folder Structure

- `backend/` - FastAPI API and LLM-powered agent orchestration
- `backend/agents_llm.py` - OpenAI-powered agents (IntakeAgent, MatchingAgent, AdvisoryAgent)
- `backend/vector_store.py` - ChromaDB vector store for semantic property search
- `backend/seed_data.py` - Seed data generator for reproducible property data
- `frontend/` - React chat UI (dark theme, ChatGPT-style)
- `docs/` - Use case, architecture, challenges and learnings

## Quick Start

### 1) Backend Setup

**Prerequisites**: OpenAI API key

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create .env file with your OpenAI API key
cp .env.example .env
# Edit .env and add: OPENAI_API_KEY=your_actual_api_key_here

# (Optional) Regenerate seed data
python seed_data.py            # 20 properties (default)
python seed_data.py --count 30 # or specify a count

# Start the server
./run.sh
```

Backend runs on `http://localhost:8000`

**Note**: The backend will initialize ChromaDB with property embeddings on startup. This takes a few seconds.

### 2) Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`

## How It Works

### LLM-Powered Agent Pipeline

1. **IntakeAgent** (OpenAI GPT-4o-mini)
   - Extracts structured buyer profile from natural language queries
   - Identifies intent (self_use, investment, rental)
   - Infers budget, bedrooms, location, property type, and amenities
   - Handles vague queries intelligently

2. **MatchingAgent** (ChromaDB + OpenAI)
   - **Semantic Search**: Uses ChromaDB vector embeddings to find relevant properties
   - Searches across 20 properties using natural language understanding
   - **LLM Scoring**: Each candidate property is scored by GPT-4o-mini considering:
     - Budget fit
     - Location match
     - Amenity alignment
     - Size appropriateness
     - Builder quality
   - Returns top 5 matches with detailed reasoning

3. **AdvisoryAgent** (OpenAI GPT-4o-mini)
   - Generates personalized recommendations based on buyer intent
   - Provides actionable next steps
   - Considers investment potential, rental yield, or self-use factors

### Semantic Search with ChromaDB

Properties are embedded using OpenAI's `text-embedding-3-small` model. Each property description includes:

- Title, location, type
- Bedrooms, bathrooms, area
- Price and amenities
- Metro distance and builder rating

Queries like "property in Mumbai" are semantically matched against these embeddings, finding relevant properties even with vague descriptions.

## Seed Data

The `backend/seed_data.py` script generates realistic Indian real-estate property data and writes it to `backend/data/properties.json`. It uses a fixed random seed (`42`) for reproducibility. Properties span multiple cities (Mumbai, Bengaluru, Hyderabad, Pune, Noida, Gurgaon, Chennai, Kolkata) with varied types (apartment, villa, studio), price ranges, and amenities.

## Core Endpoints

- `POST /api/recommend` - run the agent pipeline and return recommendations
- `GET /api/properties` - list available properties
- `GET /health` - service health check

## Example cURL

```bash
curl -X POST http://localhost:8000/api/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Looking for family apartment near metro with parking in Mumbai under 1.8 crore",
    "budget": 18000000,
    "min_bedrooms": 2,
    "preferred_locality": "Andheri West",
    "property_type": "apartment",
    "must_haves": ["parking", "metro_nearby", "security"]
  }'
```

## Deliverables Mapping

- Use case: `docs/use-case.md`
- Architecture Draw.io: `docs/architecture.drawio`
- Architecture Mermaid: `docs/architecture-mermaid.md`
- Challenges and learnings: `docs/challenges-learnings.md`
- Sample output: `docs/sample-output.md`

## Notes

- The agent pipeline is deterministic for local reliability and easy evaluation.
- Trace data is returned for every agent step to improve explainability and debugging.
- The frontend is a ChatGPT-style dark-themed chat interface with suggestion prompts, inline property cards, collapsible agent trace, and a filters popover for advanced search parameters.
