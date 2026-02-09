# Sample Output

## Input
```json
{
  "message": "Looking for a family apartment near metro with parking in Mumbai under 1.8 crore",
  "budget": 18000000,
  "min_bedrooms": 2,
  "preferred_locality": "Andheri West",
  "property_type": "apartment",
  "must_haves": ["parking", "metro_nearby", "security"]
}
```

## Output (example)
```json
{
  "summary": "Top match is Sunset Residency 3BHK in Andheri West with fit score 94.28. For self_use intent, shortlist 2-3 properties and schedule site visits this week. Verify legal docs, maintenance charges, and recent resale trends before final negotiation.",
  "recommendations": [
    {
      "property": {
        "id": "P-101",
        "title": "Sunset Residency 3BHK",
        "locality": "Andheri West",
        "city": "Mumbai",
        "type": "apartment",
        "price": 18500000,
        "bedrooms": 3,
        "bathrooms": 2,
        "area_sqft": 1280,
        "amenities": ["parking", "gym", "metro_nearby", "security"],
        "distance_to_metro_km": 0.7,
        "builder_rating": 4.3
      },
      "score": 94.28,
      "score_breakdown": {
        "budget_fit": 0.972,
        "bedroom_fit": 1.0,
        "amenity_fit": 1.0,
        "location_fit": 1.0,
        "builder_quality": 0.86
      },
      "reasons": [
        "Price INR 18,500,000 vs budget INR 18,000,000",
        "3 bedrooms and 1280 sqft",
        "Amenities matched: metro_nearby, parking, security",
        "Locality match score for Andheri West: 1.00"
      ]
    }
  ],
  "trace": [
    { "agent": "IntakeAgent" },
    { "agent": "MatchingAgent" },
    { "agent": "AdvisoryAgent" }
  ]
}
```
