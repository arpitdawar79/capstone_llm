# Architecture - Mermaid

```mermaid
flowchart LR
    U[Buyer / Sales Advisor] --> FE[React Frontend]
    FE --> API[FastAPI Backend]
    API --> O[Orchestrator]

    O --> A1[IntakeAgent\nNormalize buyer intent]
    O --> A2[MatchingAgent\nScore properties]
    O --> A3[AdvisoryAgent\nGenerate summary]

    A2 --> DB[(Property Dataset JSON)]
    API --> R[Recommendation Response\nSummary + Top Matches + Trace]
    R --> FE
```

## Agent Collaboration Flow
```mermaid
sequenceDiagram
    participant UI as React UI
    participant BE as FastAPI
    participant OR as Orchestrator
    participant I as IntakeAgent
    participant M as MatchingAgent
    participant A as AdvisoryAgent

    UI->>BE: POST /api/recommend
    BE->>OR: run(request)
    OR->>I: normalize_profile(request)
    I-->>OR: profile
    OR->>M: score(profile, properties)
    M-->>OR: ranked_matches
    OR->>A: create_summary(profile, matches)
    A-->>OR: summary
    OR-->>BE: {summary, recommendations, trace}
    BE-->>UI: JSON response
```
