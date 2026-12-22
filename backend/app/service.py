"""Runs one chat turn and shapes the agent's raw output into our API response."""
import json
import re

from langchain_core.messages import HumanMessage, ToolMessage

from .agent import get_agent

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


def text_of(content) -> str:
    """Message content can be a string or a list of blocks; always return clean text."""
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        text = "".join(parts)
    else:
        text = str(content)
    return _THINK.sub("", text).strip()  # drop leaked reasoning blocks, if any


def _parse_results(content) -> list[dict]:
    if isinstance(content, dict):
        data = content
    elif isinstance(content, str):
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            return []
    else:
        return []
    results = data.get("results", []) if isinstance(data, dict) else []
    return [r for r in results if isinstance(r, dict) and r.get("url")]


def extract_sources(messages) -> list[dict]:
    """Collect de-duplicated {title, url} from search results used in the CURRENT turn only."""
    last_human = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
    seen: dict[str, dict] = {}
    for m in messages[last_human + 1:]:
        if isinstance(m, ToolMessage):
            for r in _parse_results(m.content):
                seen.setdefault(r["url"], {"title": r.get("title") or r["url"], "url": r["url"]})
    return list(seen.values())


def run_chat(session_id: str, message: str) -> dict:
    agent = get_agent()
    result = agent.invoke(
        {"messages": [{"role": "user", "content": message}]},
        config={"configurable": {"thread_id": session_id}},
    )
    messages = result["messages"]
    return {
        "reply": text_of(messages[-1].content),
        "sources": extract_sources(messages),
        # Placeholders: Phase 2 middleware fills these, Phase 3 UI renders them.
        "trace": [],
        "flags": {"emergency": False, "blocked": False, "rewritten": False},
    }