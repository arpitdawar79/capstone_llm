# API Flow - Agent System Integration (Web App)

## Base Components
- Client Web App
- API Gateway
- Orchestrator API
- Queue + Worker
- Vector DB
- LLM API
- PostgreSQL

## Endpoints
1. `POST /v1/tasks`
- Purpose: submit a new user task to multi-agent pipeline.
- Auth: `Authorization: Bearer <JWT>`
- Request body:
```json
{
  "task": "Research AI adoption in retail and summarize key risks",
  "tenant_id": "retail-co",
  "priority": "normal"
}
```
- Response:
```json
{
  "task_id": "tsk_9f3d7",
  "status": "queued"
}
```

2. `GET /v1/tasks/{task_id}`
- Purpose: fetch task state and final result.
- Response while running:
```json
{
  "task_id": "tsk_9f3d7",
  "status": "running",
  "current_stage": "analysis_agent"
}
```
- Response when done:
```json
{
  "task_id": "tsk_9f3d7",
  "status": "completed",
  "result": {
    "summary": "...",
    "risks": ["..."],
    "recommended_actions": ["..."]
  },
  "sources": [
    "doc://knowledge-base/retail-report-2025",
    "doc://knowledge-base/cfo-brief-q4"
  ]
}
```

## Sequence (High Level)
1. Client submits task to `POST /v1/tasks`.
2. Gateway validates JWT, applies rate limits, and forwards request.
3. Orchestrator persists initial state (`queued`) in PostgreSQL and enqueues work.
4. Worker executes: `research -> analysis -> summary`.
5. Worker calls Vector DB for retrieval and LLM API for reasoning.
6. Worker writes intermediate and final states to PostgreSQL.
7. Client polls `GET /v1/tasks/{task_id}` to receive status and final output.

## Failure Handling
- Tool/LLM timeouts -> retry with exponential backoff.
- Partial agent failure -> mark task `failed`, store `error_code`, preserve trace.
- Max retries exceeded -> return deterministic failure payload.
