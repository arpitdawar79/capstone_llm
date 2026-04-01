from __future__ import annotations

import json
import logging
import os
import secrets
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from openai import OpenAI

from agents_llm import (
    AdvisoryAgent,
    IntakeAgent,
    MatchingAgent,
    RealEstateOrchestrator,
)
from models import BuyerRequest, Property, RecommendationResponse
from vector_store import PropertyVectorStore

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "data" / "properties.json"

# API Security Configuration
API_KEY = os.getenv("API_KEY")
API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str | None = Security(API_KEY_HEADER)) -> str:
    """Verify the API key from request header.
    
    Returns:
        The validated API key
        
    Raises:
        HTTPException: If API key is missing or invalid
    """
    if not API_KEY:
        logger.error("API_KEY not configured on server")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API authentication not configured"
        )
    
    if not api_key:
        logger.warning("API request missing X-API-Key header")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key header (X-API-Key)"
        )
    
    # Constant-time comparison to prevent timing attacks
    if not secrets.compare_digest(api_key, API_KEY):
        logger.warning("Invalid API key provided")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid API key"
        )
    
    return api_key


def load_properties() -> list[Property]:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return [Property(**item) for item in raw]


# Initialize FastAPI
app = FastAPI(
    title="Real Estate Agent Orchestrator API (LLM-Powered)",
    version="2.1.0",
    description="Production-grade multi-agent real estate recommendation API with API key authentication"
)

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
    allow_headers=["*", "X-API-Key"],
)

# Global state
properties_cache: list[Property] = []
orchestrator: RealEstateOrchestrator | None = None
vector_store: PropertyVectorStore | None = None


@app.on_event("startup")
async def startup_event():
    """Initialize OpenAI, ChromaDB, and agents on startup."""
    global properties_cache, orchestrator, vector_store
    
    # Check for API key configuration
    if not API_KEY:
        logger.warning("API_KEY not set. API authentication will not work.")
    else:
        logger.info("API key authentication configured")
    
    # Check for OpenAI API key
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        logger.warning("OPENAI_API_KEY not found. LLM features will be disabled.")
        return
    
    # Initialize OpenAI client
    openai_client = OpenAI(api_key=openai_api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    
    # Load properties
    properties_cache = load_properties()
    logger.info(f"Loaded {len(properties_cache)} properties")
    
    # Initialize ChromaDB vector store
    vector_store = PropertyVectorStore(openai_client=openai_client)
    logger.info("Initializing ChromaDB with property embeddings...")
    vector_store.initialize(properties_cache)
    logger.info("ChromaDB initialized successfully")
    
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
    logger.info("LLM-powered agent orchestrator initialized")


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "llm_enabled": orchestrator is not None,
        "properties_loaded": len(properties_cache),
        "api_auth_enabled": API_KEY is not None
    }


@app.get("/api/properties", response_model=list[Property])
def list_properties() -> list[Property]:
    return properties_cache


@app.post("/api/recommend", response_model=RecommendationResponse)
def recommend(
    body: BuyerRequest,
    api_key: str = Depends(verify_api_key)
) -> RecommendationResponse:
    """Get property recommendations based on buyer requirements.
    
    Requires X-API-Key header for authentication.
    """
    start_time = time.time()
    
    if not orchestrator:
        logger.error("Recommendation request received but orchestrator not initialized")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not ready. Please ensure OPENAI_API_KEY is set in .env file."
        )
    
    try:
        result = orchestrator.run(body.model_dump(), properties_cache)
        duration = time.time() - start_time
        logger.info(f"Recommendation generated in {duration:.2f}s for request")
        return RecommendationResponse(**result)
    except Exception as e:
        logger.error(f"Error generating recommendations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate recommendations"
        )
