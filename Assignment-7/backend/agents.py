from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from models import AgentTrace, MatchResult, NormalizedBuyerProfile, Property


@dataclass
class IntakeAgent:
    name: str = "IntakeAgent"

    def run(self, payload: dict[str, Any]) -> tuple[NormalizedBuyerProfile, AgentTrace]:
        message = payload["message"].lower()
        must_haves = {item.strip().lower() for item in payload.get("must_haves", []) if item.strip()}

        # Extract lightweight intent and preferences from free text.
        intent = "self_use"
        if "investment" in message or "rental yield" in message:
            intent = "investment"
        elif "rent" in message or "lease" in message:
            intent = "rental"

        keyword_to_amenity = {
            "metro": "metro_nearby",
            "parking": "parking",
            "pool": "pool",
            "gym": "gym",
            "security": "security",
            "garden": "garden",
            "school": "school_nearby",
        }
        for keyword, amenity in keyword_to_amenity.items():
            if keyword in message:
                must_haves.add(amenity)

        # Use more flexible defaults for short/vague queries
        budget = payload.get("budget")
        min_bedrooms = payload.get("min_bedrooms")
        
        if not budget:
            budget = 25000000 if len(message.split()) <= 3 else 10000000
        if not min_bedrooms:
            min_bedrooms = 1 if len(message.split()) <= 3 else 2
        
        preferred_locality = payload.get("preferred_locality")

        # Extract locality/city from message if not explicitly provided
        if not preferred_locality:
            locality_keywords = [
                "andheri west", "andheri", "powai", "bandra east", "bandra", "nerul",
                "thane west", "thane", "whitefield", "koramangala", "electronic city",
                "hsr layout", "sarjapur road", "sarjapur", "gachibowli", "hitec city",
                "kondapur", "baner", "hinjewadi", "kharadi", "noida sector 62",
                "noida sector 150", "noida", "gurgaon sector 56", "gurgaon",
                "dwarka expressway", "ghaziabad", "adyar", "omr", "salt lake",
                "new town", "navi mumbai", "mumbai", "bengaluru", "bangalore",
                "hyderabad", "pune", "chennai", "kolkata"
            ]
            for loc in locality_keywords:
                if loc in message:
                    preferred_locality = loc.title()
                    break

        priority_notes = []
        if "urgent" in message:
            priority_notes.append("Buyer indicated urgency")
        if "family" in message:
            priority_notes.append("Family-focused preference")
        if "near metro" in message or "metro" in message:
            priority_notes.append("Commute convenience prioritized")

        normalized = NormalizedBuyerProfile(
            intent=intent,
            budget=budget,
            min_bedrooms=min_bedrooms,
            preferred_locality=preferred_locality,
            property_type=payload.get("property_type"),
            must_haves=sorted(must_haves),
            priority_notes=priority_notes,
        )

        trace = AgentTrace(
            agent=self.name,
            input=payload,
            output=normalized.model_dump(),
        )
        return normalized, trace


@dataclass
class MatchingAgent:
    name: str = "MatchingAgent"

    def run(self, profile: NormalizedBuyerProfile, properties: list[Property]) -> tuple[list[MatchResult], AgentTrace]:
        results: list[MatchResult] = []

        for prop in properties:
            if prop.bedrooms < profile.min_bedrooms:
                continue
            if profile.property_type and prop.type != profile.property_type:
                continue

            budget_ratio = prop.price / profile.budget
            if budget_ratio > 1.25:
                continue

            score_breakdown = {
                "budget_fit": max(0.0, 1.0 - abs(1 - budget_ratio)),
                "bedroom_fit": min(1.0, prop.bedrooms / max(1, profile.min_bedrooms)),
                "amenity_fit": self._amenity_fit(profile.must_haves, prop.amenities),
                "location_fit": self._location_fit(profile.preferred_locality, prop),
                "builder_quality": prop.builder_rating / 5.0,
            }

            weighted = (
                0.25 * score_breakdown["budget_fit"]
                + 0.15 * score_breakdown["bedroom_fit"]
                + 0.15 * score_breakdown["amenity_fit"]
                + 0.35 * score_breakdown["location_fit"]
                + 0.10 * score_breakdown["builder_quality"]
            )

            reasons = [
                f"Price INR {prop.price:,} vs budget INR {profile.budget:,}",
                f"{prop.bedrooms} bedrooms and {prop.area_sqft} sqft",
                f"Amenities matched: {', '.join(sorted(set(prop.amenities) & set(profile.must_haves))) or 'none explicit'}",
            ]
            if profile.preferred_locality:
                reasons.append(f"Locality match score for {profile.preferred_locality}: {score_breakdown['location_fit']:.2f}")

            results.append(
                MatchResult(
                    property=prop,
                    score=round(weighted * 100, 2),
                    score_breakdown={k: round(v, 3) for k, v in score_breakdown.items()},
                    reasons=reasons,
                )
            )

        top_matches = sorted(results, key=lambda item: item.score, reverse=True)[:5]

        trace = AgentTrace(
            agent=self.name,
            input={
                "normalized_profile": profile.model_dump(),
                "property_count": len(properties),
            },
            output={
                "returned": len(top_matches),
                "property_ids": [item.property.id for item in top_matches],
            },
        )
        return top_matches, trace

    @staticmethod
    def _amenity_fit(must_haves: list[str], amenities: list[str]) -> float:
        if not must_haves:
            return 0.75
        overlap = set(must_haves) & set(amenities)
        return len(overlap) / len(must_haves)

    @staticmethod
    def _location_fit(preferred_locality: str | None, prop: Property) -> float:
        if not preferred_locality:
            return 0.7
        pref_lower = preferred_locality.strip().lower()
        locality_lower = prop.locality.strip().lower()
        city_lower = prop.city.strip().lower()
        
        # Exact match on locality
        if pref_lower == locality_lower:
            return 1.0
        # Match on city
        if pref_lower == city_lower:
            return 0.85
        # Partial match (e.g., "andheri" matches "andheri west")
        if pref_lower in locality_lower or locality_lower in pref_lower:
            return 0.9
        if pref_lower in city_lower or city_lower in pref_lower:
            return 0.75
        # No match - penalize heavily
        return 0.2


@dataclass
class AdvisoryAgent:
    name: str = "AdvisoryAgent"

    def run(self, profile: NormalizedBuyerProfile, matches: list[MatchResult]) -> tuple[str, AgentTrace]:
        if not matches:
            summary = (
                "No strong matches were found under current constraints. "
                "Try increasing budget by 10-15%, reducing minimum bedrooms, "
                "or widening locality constraints."
            )
        else:
            best = matches[0]
            summary = (
                f"Top match is {best.property.title} in {best.property.locality} with fit score {best.score}. "
                f"For {profile.intent} intent, shortlist 2-3 properties and schedule site visits this week. "
                "Verify legal docs, maintenance charges, and recent resale trends before final negotiation."
            )

        trace = AgentTrace(
            agent=self.name,
            input={
                "intent": profile.intent,
                "match_count": len(matches),
            },
            output={
                "summary": summary,
            },
        )
        return summary, trace


@dataclass
class RealEstateOrchestrator:
    intake_agent: IntakeAgent = field(default_factory=IntakeAgent)
    matching_agent: MatchingAgent = field(default_factory=MatchingAgent)
    advisory_agent: AdvisoryAgent = field(default_factory=AdvisoryAgent)

    def run(self, request_payload: dict[str, Any], properties: list[Property]) -> dict[str, Any]:
        profile, intake_trace = self.intake_agent.run(request_payload)
        matches, matching_trace = self.matching_agent.run(profile, properties)
        summary, advisory_trace = self.advisory_agent.run(profile, matches)

        return {
            "summary": summary,
            "recommendations": [item.model_dump() for item in matches],
            "trace": [
                intake_trace.model_dump(),
                matching_trace.model_dump(),
                advisory_trace.model_dump(),
            ],
        }
