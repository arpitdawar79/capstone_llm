from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class BuyerRequest(BaseModel):
    message: str = Field(min_length=5, max_length=600)
    budget: int | None = Field(default=None, ge=1000000, le=100000000)
    min_bedrooms: int | None = Field(default=None, ge=1, le=6)
    preferred_locality: str | None = Field(default=None, max_length=80)
    property_type: Literal["apartment", "villa", "studio"] | None = None
    must_haves: list[str] = Field(default_factory=list)


class NormalizedBuyerProfile(BaseModel):
    intent: Literal["self_use", "investment", "rental"]
    budget: int
    min_bedrooms: int
    preferred_locality: str | None
    property_type: str | None
    must_haves: list[str]
    priority_notes: list[str]


class Property(BaseModel):
    id: str
    title: str
    locality: str
    city: str
    type: str
    price: int
    bedrooms: int
    bathrooms: int
    area_sqft: int
    amenities: list[str]
    distance_to_metro_km: float
    builder_rating: float


class MatchResult(BaseModel):
    property: Property
    score: float
    score_breakdown: dict[str, float]
    reasons: list[str]


class AgentTrace(BaseModel):
    agent: str
    input: dict[str, Any]
    output: dict[str, Any]


class RecommendationResponse(BaseModel):
    summary: str
    recommendations: list[MatchResult]
    trace: list[AgentTrace]
