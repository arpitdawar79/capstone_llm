"""Assignment 3: Simple LangChain pipeline

Flow:
User input -> LLM -> Tool call (if needed) -> Final response
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI


@tool
def calculator(expression: str) -> str:
    """Evaluate a basic math expression like '12 * (4 + 1)'."""
    allowed = set("0123456789+-*/(). %")
    if not set(expression) <= allowed:
        return "Error: expression contains unsupported characters."

    try:
        # Safe eval boundary for simple arithmetic only.
        result = eval(expression, {"__builtins__": {}}, {})
        return str(result)
    except Exception as exc:  # noqa: BLE001
        return f"Error evaluating expression: {exc}"


@tool
def faq_lookup(topic: str) -> str:
    """Return answers from a tiny support FAQ knowledge base."""
    kb = {
        "refund": "Refunds are allowed within 30 days with valid proof of purchase.",
        "shipping": "Standard shipping takes 3-5 business days.",
        "support": "Support is available Monday-Friday, 9 AM-6 PM.",
    }
    key = topic.strip().lower()
    return kb.get(key, "No FAQ entry found for that topic.")


def run_pipeline(user_input: str, model: str = "gpt-4o-mini", debug: bool = False) -> str:
    """Run one pass of tool-calling pipeline.

    1) Send user input to the LLM with available tools.
    2) If model requests tools, execute each tool call.
    3) Return final answer from the LLM.
    """
    tools = [calculator, faq_lookup]
    tool_map = {t.name: t for t in tools}

    llm = ChatOpenAI(model=model, temperature=0).bind_tools(tools)

    messages: list[Any] = [
        SystemMessage(
            content=(
                "You are a helpful assistant. "
                "Use tools when calculation or FAQ lookup is needed. "
                "If no tool is needed, answer directly and briefly."
            )
        ),
        HumanMessage(content=user_input),
    ]

    first_ai: AIMessage = llm.invoke(messages)
    messages.append(first_ai)

    if debug:
        print("\\n[DEBUG] First model response:")
        print(first_ai)

    for call in first_ai.tool_calls:
        name = call["name"]
        args = call.get("args", {})
        call_id = call["id"]

        if debug:
            print(f"\\n[DEBUG] Tool requested: {name} args={args}")

        if name not in tool_map:
            tool_result = f"Error: unknown tool '{name}'"
        else:
            try:
                tool_result = tool_map[name].invoke(args)
            except Exception as exc:  # noqa: BLE001
                tool_result = f"Error running tool '{name}': {exc}"

        messages.append(
            ToolMessage(
                content=json.dumps({"tool": name, "result": tool_result}),
                tool_call_id=call_id,
            )
        )

        if debug:
            print(f"[DEBUG] Tool result: {tool_result}")

    final_ai: AIMessage = llm.invoke(messages)

    if debug:
        print("\\n[DEBUG] Final model response:")
        print(final_ai)

    return str(final_ai.content)


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple LangChain tool-calling pipeline")
    parser.add_argument("--input", required=True, help="User query")
    parser.add_argument("--model", default="gpt-4o-mini", help="OpenAI model name")
    parser.add_argument("--debug", action="store_true", help="Print debug details")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY is not set.")

    output = run_pipeline(user_input=args.input, model=args.model, debug=args.debug)
    print("\\nResponse:")
    print(output)


if __name__ == "__main__":
    main()
