# Assignment 7 - Capstone Mini Project (Real Estate)

## Project Name
HomeMatch AI - Agent-Based Real Estate Recommendation System

## Objective Coverage
This project provides an end-to-end, runnable full stack implementation:
- Frontend: React (Vite)
- Backend: Python FastAPI
- Multi-agent orchestration: Intake -> Matching -> Advisory

## Folder Structure
- `backend/` - FastAPI API and agent orchestration logic
- `frontend/` - React UI
- `docs/` - Use case, architecture (Draw.io + Mermaid), challenges and learnings

## Quick Start

### 1) Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./run.sh
```
Backend runs on `http://localhost:8000`

### 2) Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend runs on `http://localhost:5173`

## Core Endpoint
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
