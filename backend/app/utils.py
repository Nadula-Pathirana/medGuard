"""Pure helpers shared by the service layer and the middleware."""
import json
import re

from langchain_core.messages import HumanMessage, ToolMessage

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
    return _THINK.sub("", text).strip()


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


def extract_sources(messages, turn_only: bool = True) -> list[dict]:
    """De-duplicated {title, url} from search results.
    turn_only=True  -> only the current turn (after the last HumanMessage)
    turn_only=False -> everything retrieved in this session/thread."""
    start = 0
    if turn_only:
        start = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1) + 1
    seen: dict[str, dict] = {}
    for m in messages[start:]:
        if isinstance(m, ToolMessage):
            for r in _parse_results(m.content):
                seen.setdefault(r["url"], {"title": r.get("title") or r["url"], "url": r["url"]})
    return list(seen.values())

def tool_used_this_turn(messages) -> bool:
    """True if the model called a tool (search) after the user's latest message."""
    last_human = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
    return any(isinstance(m, ToolMessage) for m in messages[last_human + 1:])
    