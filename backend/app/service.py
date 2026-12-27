"""Runs one chat turn and shapes the agent's raw output into our API response."""
from .agent import get_agent
from .utils import extract_sources, text_of

_PUBLIC_FLAGS = ("emergency", "blocked", "rewritten")


def compose_reply(messages, appendix: list[str]) -> str:
    """The saved answer + display-only notices. Notices already present in the body are skipped."""
    body = text_of(messages[-1].content)
    extras = [a for a in appendix if a and a not in body]
    return "\n\n".join([body, *extras])


def run_chat(session_id: str, message: str, agent=None) -> dict:
    agent = agent or get_agent()
    result = agent.invoke(
        {"messages": [{"role": "user", "content": message}]},
        config={"configurable": {"thread_id": session_id}},
    )
    messages = result["messages"]
    raw_flags = result.get("flags") or {}
    return {
        "reply": compose_reply(messages, result.get("appendix") or []),
        "sources": extract_sources(messages),
        "trace": result.get("trace") or [],
        "flags": {k: bool(raw_flags.get(k, False)) for k in _PUBLIC_FLAGS},
    }