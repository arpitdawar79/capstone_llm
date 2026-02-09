# API Flow

## Endpoint
`POST /api/recommend`

## Request
```json
{
  "message": "Looking for family apartment near metro with parking in Mumbai under 1.8 crore",
  "budget": 18000000,
  "min_bedrooms": 2,
  "preferred_locality": "Andheri West",
  "property_type": "apartment",
  "must_haves": ["parking", "metro_nearby", "security"]
}
```

## Response (shape)
```json
{
  "summary": "Top match is ...",
  "recommendations": [
    {
      "property": { "id": "P-101", "title": "..." },
      "score": 90.0,
      "score_breakdown": {
        "budget_fit": 0.95,
        "bedroom_fit": 1,
        "amenity_fit": 1,
        "location_fit": 1,
        "builder_quality": 0.86
      },
      "reasons": ["..."]
    }
  ],
  "trace": [
    { "agent": "IntakeAgent", "input": {}, "output": {} },
    { "agent": "MatchingAgent", "input": {}, "output": {} },
    { "agent": "AdvisoryAgent", "input": {}, "output": {} }
  ]
}
```
