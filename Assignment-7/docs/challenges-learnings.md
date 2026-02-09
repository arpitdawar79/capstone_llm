# Challenges Faced and Learnings

## Challenges
1. Requirement ambiguity from natural language input.
- Buyer text may omit critical fields (budget, bedrooms, locality).

2. Balancing score explainability vs ranking quality.
- Highly complex scoring improves precision but reduces transparency.

3. Frontend-backend contract stability.
- Small schema changes can break UI rendering.

4. Deterministic behavior without external LLM dependency.
- Needed consistent local logic for offline/demo reliability.

## Learnings
1. Agent role separation improves maintainability.
- Intake, matching, and advisory can be evolved independently.

2. Trace output is essential for debugging and trust.
- Returning each agent's output makes decision paths auditable.

3. Structured schemas reduce integration errors.
- Pydantic validation caught malformed input early.

4. Progressive enhancement path is clear.
- Current rule-based agents can be upgraded with LLM/RAG while preserving API contracts.
