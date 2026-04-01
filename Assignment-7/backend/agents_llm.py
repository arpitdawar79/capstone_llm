"""
LLM-powered agent orchestration using OpenAI and ChromaDB.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI

from models import AgentTrace, MatchResult, NormalizedBuyerProfile, Property
from prompt_loader import PromptLoader
from vector_store import PropertyVectorStore


@dataclass
class IntakeAgent:
    """Extracts buyer intent and preferences using OpenAI LLM."""
    
    name: str = "IntakeAgent"
    openai_client: OpenAI = field(default=None)
    model: str = field(default="gpt-4o-mini")

    def run(self, payload: dict[str, Any]) -> tuple[NormalizedBuyerProfile, AgentTrace]:
        """Extract structured buyer profile from natural language query."""
        message = payload["message"]
        
        # Load prompts from external files
        system_prompt = PromptLoader.get_system_prompt("intake")
        user_prompt = PromptLoader.get_user_prompt(
            "intake",
            message=message,
            budget=payload.get("budget"),
            min_bedrooms=payload.get("min_bedrooms"),
            preferred_locality=payload.get("preferred_locality"),
            property_type=payload.get("property_type"),
            must_haves=payload.get("must_haves", [])
        )

        # Call OpenAI
        response = self.openai_client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )

        # Parse LLM response
        extracted = json.loads(response.choices[0].message.content)
        
        # Override with explicit values from payload if provided
        if payload.get("budget"):
            extracted["budget"] = payload["budget"]
        if payload.get("min_bedrooms"):
            extracted["min_bedrooms"] = payload["min_bedrooms"]
        if payload.get("preferred_locality"):
            extracted["preferred_locality"] = payload["preferred_locality"]
        if payload.get("property_type"):
            extracted["property_type"] = payload["property_type"]
        if payload.get("must_haves"):
            extracted["must_haves"] = payload["must_haves"]

        # Create normalized profile
        normalized = NormalizedBuyerProfile(
            intent=extracted.get("intent", "self_use"),
            budget=extracted.get("budget", 15000000),
            min_bedrooms=extracted.get("min_bedrooms", 2),
            preferred_locality=extracted.get("preferred_locality"),
            property_type=extracted.get("property_type"),
            must_haves=extracted.get("must_haves", []),
            priority_notes=extracted.get("priority_notes", [])
        )

        trace = AgentTrace(
            agent=self.name,
            input=payload,
            output=normalized.model_dump()
        )
        
        return normalized, trace


@dataclass
class MatchingAgent:
    """Matches properties using ChromaDB semantic search and LLM scoring."""
    
    name: str = "MatchingAgent"
    vector_store: PropertyVectorStore = field(default=None)
    openai_client: OpenAI = field(default=None)
    model: str = field(default="gpt-4o-mini")

    def run(
        self,
        profile: NormalizedBuyerProfile,
        properties: list[Property]
    ) -> tuple[list[MatchResult], AgentTrace]:
        """Find and score matching properties using semantic search + LLM."""
        
        # Build semantic search query
        search_query = self._build_search_query(profile)
        
        # Semantic search with ChromaDB
        candidate_props = self.vector_store.search(
            query=search_query,
            n_results=15  # Get more candidates for LLM to score
        )
        
        # Convert to Property objects
        candidates = [Property(**p) for p in candidate_props]
        
        # Filter by hard constraints
        filtered = []
        for prop in candidates:
            if prop.bedrooms < profile.min_bedrooms:
                continue
            if profile.property_type and prop.type != profile.property_type:
                continue
            budget_ratio = prop.price / profile.budget
            if budget_ratio > 1.3:  # Allow 30% over budget
                continue
            filtered.append(prop)
        
        # Score properties using LLM
        results = []
        for prop in filtered[:10]:  # Score top 10 candidates
            score, breakdown, reasons = self._score_property_with_llm(profile, prop)
            results.append(
                MatchResult(
                    property=prop,
                    score=score,
                    score_breakdown=breakdown,
                    reasons=reasons
                )
            )
        
        # Sort by score
        top_matches = sorted(results, key=lambda x: x.score, reverse=True)[:5]
        
        trace = AgentTrace(
            agent=self.name,
            input={
                "normalized_profile": profile.model_dump(),
                "property_count": len(properties),
                "semantic_candidates": len(candidate_props),
                "filtered_candidates": len(filtered)
            },
            output={
                "returned": len(top_matches),
                "property_ids": [item.property.id for item in top_matches]
            }
        )
        
        return top_matches, trace

    def _build_search_query(self, profile: NormalizedBuyerProfile) -> str:
        """Build natural language query for semantic search."""
        parts = []
        
        if profile.preferred_locality:
            parts.append(f"property in {profile.preferred_locality}")
        
        if profile.property_type:
            parts.append(f"{profile.property_type}")
        
        parts.append(f"{profile.min_bedrooms}+ bedrooms")
        
        budget_cr = profile.budget / 10000000
        parts.append(f"around {budget_cr:.1f} crore INR")
        
        if profile.must_haves:
            parts.append(f"with {', '.join(profile.must_haves)}")
        
        if profile.intent == "investment":
            parts.append("good investment potential")
        elif profile.intent == "rental":
            parts.append("suitable for rental")
        
        return " ".join(parts)

    def _score_property_with_llm(
        self,
        profile: NormalizedBuyerProfile,
        prop: Property
    ) -> tuple[float, dict[str, float], list[str]]:
        """Score a property using LLM reasoning."""
        
        system_prompt = PromptLoader.get_system_prompt("matching")
        user_prompt = PromptLoader.get_user_prompt(
            "matching",
            intent=profile.intent,
            budget=profile.budget,
            min_bedrooms=profile.min_bedrooms,
            preferred_locality=profile.preferred_locality,
            property_type=profile.property_type,
            must_haves=profile.must_haves,
            priority_notes=profile.priority_notes,
            title=prop.title,
            locality=prop.locality,
            city=prop.city,
            type=prop.type,
            price=prop.price,
            bedrooms=prop.bedrooms,
            bathrooms=prop.bathrooms,
            area_sqft=prop.area_sqft,
            amenities=prop.amenities,
            distance_to_metro_km=prop.distance_to_metro_km,
            builder_rating=prop.builder_rating
        )

        try:
            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3
            )
            
            result = json.loads(response.choices[0].message.content)
            score = result.get("overall_score", 50.0)
            breakdown = result.get("score_breakdown", {
                "budget_fit": 0.5,
                "location_fit": 0.5,
                "amenity_fit": 0.5,
                "size_fit": 0.5,
                "quality_fit": 0.5
            })
            reasons = result.get("reasons", ["Property evaluated by AI"])
            
            return score, breakdown, reasons
            
        except Exception as e:
            # Fallback to simple scoring if LLM fails
            budget_ratio = prop.price / profile.budget
            score = max(0, 100 * (1 - abs(1 - budget_ratio)))
            breakdown = {"budget_fit": 1 - abs(1 - budget_ratio)}
            reasons = [f"Price INR {prop.price:,} vs budget INR {profile.budget:,}"]
            return score, breakdown, reasons


@dataclass
class AdvisoryAgent:
    """Generates personalized recommendations using OpenAI LLM."""
    
    name: str = "AdvisoryAgent"
    openai_client: OpenAI = field(default=None)
    model: str = field(default="gpt-4o-mini")

    def run(
        self,
        profile: NormalizedBuyerProfile,
        matches: list[MatchResult]
    ) -> tuple[str, AgentTrace]:
        """Generate personalized advisory summary using LLM."""
        
        if not matches:
            summary = (
                "No strong matches were found under current constraints. "
                "Try increasing budget by 10-15%, reducing minimum bedrooms, "
                "or widening locality constraints."
            )
        else:
            system_prompt = PromptLoader.get_system_prompt("advisory")

            matches_context = []
            for i, match in enumerate(matches[:3], 1):
                prop = match.property
                matches_context.append(
                    f"{i}. {prop.title} in {prop.locality}, {prop.city} - "
                    f"INR {prop.price:,}, {prop.bedrooms}BHK, Score: {match.score}"
                )

            user_prompt = PromptLoader.get_user_prompt(
                "advisory",
                intent=profile.intent,
                budget=profile.budget,
                min_bedrooms=profile.min_bedrooms,
                preferred_locality=profile.preferred_locality,
                must_haves=profile.must_haves,
                matches_context="\n".join(matches_context)
            )

            try:
                response = self.openai_client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.7,
                    max_tokens=200
                )
                summary = response.choices[0].message.content.strip()
            except Exception:
                # Fallback
                best = matches[0]
                summary = (
                    f"Top match is {best.property.title} in {best.property.locality} "
                    f"with fit score {best.score}. For {profile.intent} intent, "
                    f"shortlist 2-3 properties and schedule site visits this week."
                )

        trace = AgentTrace(
            agent=self.name,
            input={
                "intent": profile.intent,
                "match_count": len(matches)
            },
            output={"summary": summary}
        )
        
        return summary, trace


@dataclass
class RealEstateOrchestrator:
    """Orchestrates the multi-agent pipeline with LLM and ChromaDB."""
    
    intake_agent: IntakeAgent = field(default=None)
    matching_agent: MatchingAgent = field(default=None)
    advisory_agent: AdvisoryAgent = field(default=None)

    def run(
        self,
        request_payload: dict[str, Any],
        properties: list[Property]
    ) -> dict[str, Any]:
        """Run the full agent pipeline."""
        profile, intake_trace = self.intake_agent.run(request_payload)
        matches, matching_trace = self.matching_agent.run(profile, properties)
        summary, advisory_trace = self.advisory_agent.run(profile, matches)

        return {
            "summary": summary,
            "recommendations": [item.model_dump() for item in matches],
            "trace": [
                intake_trace.model_dump(),
                matching_trace.model_dump(),
                advisory_trace.model_dump()
            ]
        }
