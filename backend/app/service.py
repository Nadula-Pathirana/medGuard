"""Runs one chat turn and shapes the agent's raw output into our API response."""
from .agent import get_agent
from .utils import extract_sources, text_of

_PUBLIC_FLAGS = ("emergency", "blocked", "rewritten")


def run_chat(session_id: str, message: str) -> dict:
    agent = get_agent()
    result = agent.invoke(
        {"messages": [{"role": "user", "content": message}]},
        config={"configurable": {"thread_id": session_id}},
    )
    messages = result["messages"]
    raw_flags = result.get("flags") or {}
    return {
        "reply": text_of(messages[-1].content),
        "sources": extract_sources(messages),
        "trace": result.get("trace") or [],  # filled by middleware (empty if middleware is off)
        "flags": {k: bool(raw_flags.get(k, False)) for k in _PUBLIC_FLAGS},
    }