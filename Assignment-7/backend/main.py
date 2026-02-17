from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI

from agents_llm import (
    AdvisoryAgent,
    IntakeAgent,
    MatchingAgent,
    RealEstateOrchestrator,
)
from models import BuyerRequest, Property, RecommendationResponse
from vector_store import PropertyVectorStore

# Load environment variables
load_dotenv()

BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "data" / "properties.json"


def load_properties() -> list[Property]:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return [Property(**item) for item in raw]


# Initialize FastAPI
app = FastAPI(title="Real Estate Agent Orchestrator API (LLM-Powered)", version="2.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
properties_cache: list[Property] = []
orchestrator: RealEstateOrchestrator | None = None
vector_store: PropertyVectorStore | None = None


@app.on_event("startup")
async def startup_event():
    """Initialize OpenAI, ChromaDB, and agents on startup."""
    global properties_cache, orchestrator, vector_store
    
    # Check for OpenAI API key
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("WARNING: OPENAI_API_KEY not found. Set it in .env file.")
        print("The API will not work without it.")
        return
    
    # Initialize OpenAI client
    openai_client = OpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    
    # Load properties
    properties_cache = load_properties()
    print(f"Loaded {len(properties_cache)} properties")
    
    # Initialize ChromaDB vector store
    vector_store = PropertyVectorStore(openai_client=openai_client)
    print("Initializing ChromaDB with property embeddings...")
    vector_store.initialize(properties_cache)
    print("ChromaDB initialized successfully")
    
    # Initialize agents
    intake_agent = IntakeAgent(
        openai_client=openai_client,
        model=model
    )
    matching_agent = MatchingAgent(
        vector_store=vector_store,
        openai_client=openai_client,
        model=model
    )
    advisory_agent = AdvisoryAgent(
        openai_client=openai_client,
        model=model
    )
    
    # Initialize orchestrator
    orchestrator = RealEstateOrchestrator(
        intake_agent=intake_agent,
        matching_agent=matching_agent,
        advisory_agent=advisory_agent
    )
    print("LLM-powered agent orchestrator initialized")


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "llm_enabled": orchestrator is not None,
        "properties_loaded": len(properties_cache)
    }


@app.get("/api/properties", response_model=list[Property])
def list_properties() -> list[Property]:
    return properties_cache


@app.post("/api/recommend", response_model=RecommendationResponse)
def recommend(body: BuyerRequest) -> RecommendationResponse:
    if not orchestrator:
        raise HTTPException(
            status_code=503,
            detail="Service not ready. Please ensure OPENAI_API_KEY is set in .env file."
        )
    
    result = orchestrator.run(body.model_dump(), properties_cache)
    return RecommendationResponse(**result)
