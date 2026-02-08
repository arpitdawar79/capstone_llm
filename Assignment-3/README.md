# Assignment 3 - LangChain Hands-on Implementation

## Deliverable 1: Code
- `langchain_pipeline.py`

## Deliverable 2: Short Explanation of Flow
This implementation wires a simple tool-calling pipeline:
1. User query is sent to an LLM (`ChatOpenAI`) with two tools bound (`calculator`, `faq_lookup`).
2. The LLM decides whether a tool is needed.
3. If tool calls are returned, the code executes them and appends `ToolMessage` results.
4. The updated message history is sent back to the LLM.
5. The LLM returns the final natural-language response.

This matches: `User input -> LLM -> Tool call -> Response`.

## Run Instructions
```bash
pip install -r requirements.txt
export OPENAI_API_KEY="your_key_here"
python langchain_pipeline.py --input "What is 18*(7+3)?" --debug
python langchain_pipeline.py --input "What is your refund policy? Use FAQ." --debug
```

## Debugging Notes
- `--debug` prints first model message, tool request details, tool outputs, and final model message.
- Unknown tool requests and tool runtime failures are caught and returned as structured errors.
