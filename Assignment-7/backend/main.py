from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agents import RealEstateOrchestrator
from models import BuyerRequest, Property, RecommendationResponse

BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "data" / "properties.json"


def load_properties() -> list[Property]:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return [Property(**item) for item in raw]


app = FastAPI(title="Real Estate Agent Orchestrator API", version="1.0.0")
orchestrator = RealEstateOrchestrator()
properties_cache = load_properties()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/properties", response_model=list[Property])
def list_properties() -> list[Property]:
    return properties_cache


@app.post("/api/recommend", response_model=RecommendationResponse)
def recommend(body: BuyerRequest) -> RecommendationResponse:
    result = orchestrator.run(body.model_dump(), properties_cache)
    return RecommendationResponse(**result)
