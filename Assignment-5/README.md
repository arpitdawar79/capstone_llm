# Assignment 5 - Multi-Agent Orchestration (CrewAI/AutoGPT style)

## Objective
Build 2-3 agents collaborating on a single task using role separation and controlled flow.

## Deliverables
- Agent roles definition
- Execution flow
- Output

## Implementation
- Script: `multi_agent_orchestration.py`
- Data: `data/research_corpus.json`
- Sample run output: `sample-output.md`

## Agent Roles Definition
1. **Research Specialist (ResearchAgent)**
- Goal: Retrieve task-relevant evidence from the local corpus.
- Responsibility: Keyword extraction, source ranking, evidence selection.

2. **Business Analyst (AnalystAgent)**
- Goal: Convert evidence into insights, risks, and recommended actions.
- Responsibility: Confidence scoring, risk identification, actionable analysis.

3. **Executive Summarizer (SummarizerAgent)**
- Goal: Produce a concise stakeholder-ready report.
- Responsibility: Final synthesis from analysis outputs only.

## Execution Flow
1. Orchestrator sends task to **ResearchAgent**.
2. **ResearchAgent** returns top evidence snippets.
3. Orchestrator sends evidence to **AnalystAgent**.
4. If confidence is low, orchestrator loops back to **ResearchAgent** with broader retrieval.
5. Orchestrator sends validated analysis to **SummarizerAgent**.
6. **SummarizerAgent** returns final output.

## Run
```bash
cd Assignment-5
python3 multi_agent_orchestration.py
python3 multi_agent_orchestration.py --json
python3 multi_agent_orchestration.py --task "Research checkout optimization in retail, analyze risks, and summarize actions."
```

## Why this satisfies evaluation criteria
- **Multi-agent understanding**: Three specialized agents collaborate on one objective.
- **Role separation**: Research, analysis, and summarization are isolated by responsibility.
- **Flow control**: Orchestrator controls sequence and includes a conditional feedback loop.
