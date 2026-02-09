"""Assignment 5: Multi-Agent Orchestration (CrewAI/AutoGPT style).

Implements 3 collaborating agents on one task:
1) ResearchAgent  -> gathers relevant evidence from local documents
2) AnalystAgent   -> converts evidence into insights and recommendations
3) SummarizerAgent-> produces final executive output

Execution flow includes a feedback loop:
If analysis confidence is low, orchestrator asks ResearchAgent for broader evidence.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).parent
DATA_PATH = BASE_DIR / "data" / "research_corpus.json"


@dataclass
class AgentResult:
    agent: str
    payload: dict[str, Any]


class ResearchAgent:
    role = "Research Specialist"
    goal = "Find task-relevant evidence from available sources"

    def run(self, task: str, corpus: list[dict[str, str]], top_k: int = 3) -> AgentResult:
        terms = self._keywords(task)
        ranked: list[tuple[int, dict[str, str]]] = []

        for doc in corpus:
            hay = f"{doc['source']} {doc['title']} {doc['content']}".lower()
            score = sum(hay.count(t) for t in terms)
            if score > 0:
                ranked.append((score, doc))

        ranked.sort(key=lambda x: x[0], reverse=True)
        selected = ranked[:top_k]

        evidence = [
            {
                "source": item[1]["source"],
                "title": item[1]["title"],
                "score": item[0],
                "excerpt": self._excerpt(item[1]["content"], terms),
            }
            for item in selected
        ]

        return AgentResult(
            agent=self.role,
            payload={
                "task": task,
                "keywords": terms,
                "evidence": evidence,
                "evidence_count": len(evidence),
            },
        )

    @staticmethod
    def _keywords(text: str) -> list[str]:
        lower = text.lower()
        words = re.findall(r"[a-zA-Z]{4,}", lower)
        stop = {
            "that",
            "with",
            "this",
            "from",
            "into",
            "about",
            "would",
            "could",
            "should",
            "build",
            "agent",
            "agents",
            "task",
        }
        unique = []
        for w in words:
            if w in stop:
                continue
            if w not in unique:
                unique.append(w)
        if "ai" in lower and "ai" not in unique:
            unique.insert(0, "ai")
        return unique[:8]

    @staticmethod
    def _excerpt(content: str, terms: list[str], max_len: int = 180) -> str:
        lines = [ln.strip() for ln in content.split(".") if ln.strip()]
        for ln in lines:
            low = ln.lower()
            if any(t in low for t in terms):
                return (ln[:max_len] + "...") if len(ln) > max_len else ln
        return (content[:max_len] + "...") if len(content) > max_len else content


class AnalystAgent:
    role = "Business Analyst"
    goal = "Transform evidence into actionable insights, risks, and actions"

    def run(self, task: str, research_payload: dict[str, Any]) -> AgentResult:
        evidence = research_payload.get("evidence", [])
        if not evidence:
            return AgentResult(
                agent=self.role,
                payload={
                    "confidence": 0.2,
                    "status": "NEEDS_MORE_RESEARCH",
                    "insights": [],
                    "risks": ["No relevant evidence retrieved."],
                    "recommended_actions": ["Expand search scope and retry retrieval."],
                },
            )

        score_total = sum(int(item["score"]) for item in evidence)
        confidence = min(0.95, 0.45 + (score_total / 20))

        insights = []
        risks = []
        actions = []

        for item in evidence:
            title = item["title"]
            excerpt = item["excerpt"]
            insights.append(f"{title}: {excerpt}")

            low = excerpt.lower()
            if "risk" in low or "increase" in low or "delay" in low:
                risks.append(f"Potential risk from {title}.")

        if not risks:
            risks.append("No explicit risk phrase found; monitor adoption and execution variance.")

        actions.append("Prioritize two high-impact pilots with measurable KPIs.")
        actions.append("Create a weekly operating review to track cost, quality, and cycle-time metrics.")

        status = "READY" if confidence >= 0.6 else "NEEDS_MORE_RESEARCH"

        return AgentResult(
            agent=self.role,
            payload={
                "confidence": round(confidence, 2),
                "status": status,
                "insights": insights[:5],
                "risks": risks[:4],
                "recommended_actions": actions,
            },
        )


class SummarizerAgent:
    role = "Executive Summarizer"
    goal = "Produce concise final report for stakeholder consumption"

    def run(
        self,
        task: str,
        research_payload: dict[str, Any],
        analysis_payload: dict[str, Any],
    ) -> AgentResult:
        lines = []
        lines.append(f"Task: {task}")
        lines.append("")
        lines.append("Key Findings:")
        for insight in analysis_payload.get("insights", [])[:3]:
            lines.append(f"- {insight}")

        lines.append("")
        lines.append("Risks:")
        for risk in analysis_payload.get("risks", [])[:3]:
            lines.append(f"- {risk}")

        lines.append("")
        lines.append("Recommended Actions:")
        for action in analysis_payload.get("recommended_actions", [])[:3]:
            lines.append(f"- {action}")

        lines.append("")
        lines.append(f"Analysis Confidence: {analysis_payload.get('confidence')}")
        lines.append(f"Evidence Used: {research_payload.get('evidence_count')}")

        return AgentResult(
            agent=self.role,
            payload={
                "final_report": "\n".join(lines),
            },
        )


class Orchestrator:
    """Controls role sequencing and feedback loop across agents."""

    def __init__(self) -> None:
        self.researcher = ResearchAgent()
        self.analyst = AnalystAgent()
        self.summarizer = SummarizerAgent()

    def run(self, task: str, corpus: list[dict[str, str]]) -> dict[str, Any]:
        trace: list[dict[str, Any]] = []

        research = self.researcher.run(task=task, corpus=corpus, top_k=3)
        trace.append({"step": 1, "agent": research.agent, "output": research.payload})

        analysis = self.analyst.run(task=task, research_payload=research.payload)
        trace.append({"step": 2, "agent": analysis.agent, "output": analysis.payload})

        # Feedback loop: low confidence -> retrieve broader context once.
        if analysis.payload.get("status") == "NEEDS_MORE_RESEARCH":
            research_retry = self.researcher.run(task=task, corpus=corpus, top_k=5)
            trace.append({"step": 3, "agent": research_retry.agent, "output": research_retry.payload})

            analysis = self.analyst.run(task=task, research_payload=research_retry.payload)
            trace.append({"step": 4, "agent": analysis.agent, "output": analysis.payload})
            research = research_retry

        summary = self.summarizer.run(
            task=task,
            research_payload=research.payload,
            analysis_payload=analysis.payload,
        )
        trace.append({"step": len(trace) + 1, "agent": summary.agent, "output": summary.payload})

        return {
            "agent_roles": [
                {
                    "name": self.researcher.role,
                    "goal": self.researcher.goal,
                },
                {
                    "name": self.analyst.role,
                    "goal": self.analyst.goal,
                },
                {
                    "name": self.summarizer.role,
                    "goal": self.summarizer.goal,
                },
            ],
            "execution_flow": [
                "ResearchAgent retrieves relevant evidence",
                "AnalystAgent evaluates evidence and confidence",
                "If low confidence, orchestrator loops back to ResearchAgent",
                "SummarizerAgent produces final stakeholder report",
            ],
            "trace": trace,
            "final_output": summary.payload["final_report"],
        }


def load_corpus() -> list[dict[str, str]]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-agent orchestration demo")
    parser.add_argument(
        "--task",
        default="Research AI adoption in retail operations, analyze risks, and summarize next actions.",
        help="Task assigned to the multi-agent team",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full structured JSON output",
    )
    args = parser.parse_args()

    corpus = load_corpus()
    output = Orchestrator().run(task=args.task, corpus=corpus)

    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print("Agent Roles:")
        for role in output["agent_roles"]:
            print(f"- {role['name']}: {role['goal']}")

        print("\nExecution Flow:")
        for i, step in enumerate(output["execution_flow"], start=1):
            print(f"{i}. {step}")

        print("\nOutput:\n")
        print(output["final_output"])


if __name__ == "__main__":
    main()
