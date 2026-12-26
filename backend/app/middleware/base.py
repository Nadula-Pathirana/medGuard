"""Shared state schema and helpers for all middleware."""
import time
from typing import Any

from langchain.agents.middleware import AgentState
from langchain_core.messages import AIMessage, HumanMessage
from typing_extensions import NotRequired

from ..utils import text_of, tool_used_this_turn

#We want to add new fields to `AgentState`. That's why we defined this class. 
class SafetyState(AgentState):
    """Agent state + our fields. Saved by the checkpointer, so it persists per session."""
    trace: NotRequired[list[dict]]      # reset at the start of every turn by AuditLog
    flags: NotRequired[dict]            # reset every turn
    appendix: NotRequired[list[str]]    # NEW: notices added AFTER the model's text; never part of chat history
    msg_count: NotRequired[int]
    tokens_used: NotRequired[int]


DEFAULT_FLAGS = {"emergency": False, "blocked": False, "rewritten": False, "fallback": False}


def start() -> float:
    return time.perf_counter()


def first_call(state) -> bool:
    """True on the first model call of a turn (the newest message is the user's).
    before_model also runs after tool results; input checks must only run once per turn."""
    msgs = state.get("messages") or []
    return bool(msgs) and isinstance(msgs[-1], HumanMessage)


def last_user_text(state) -> str:
    for m in reversed(state.get("messages") or []):
        if isinstance(m, HumanMessage):
            return text_of(m.content)
    return ""


def trace_update(state, layer: str, action: str, detail: str = "", t0: float | None = None,
                 flags: dict | None = None) -> dict[str, Any]:
    """Return a state update that appends one trace entry and merges flags."""
    ms = (time.perf_counter() - t0) * 1000 if t0 is not None else 0.0
    trace = list(state.get("trace") or [])
    trace.append({"layer": layer, "action": action, "detail": detail, "ms": round(ms, 1)})
    merged = {**DEFAULT_FLAGS, **(state.get("flags") or {}), **(flags or {})}
    return {"trace": trace, "flags": merged}


def short_circuit(state, layer: str, action: str, detail: str, t0: float, reply: str,
                  flags: dict | None = None) -> dict[str, Any]:
    """Skip the model: answer with a fixed message and jump to the end of the agent run."""
    return {
        **trace_update(state, layer, action, detail, t0, flags),
        "messages": [AIMessage(content=reply)],
        "jump_to": "end",
    }

def is_health_related(state, patterns) -> bool:
    """True if the model searched this turn, or the USER's message uses health vocabulary.
    Only the user's words count: the assistant's own reply must not turn small talk into a medical exchange."""
    if tool_used_this_turn(state.get("messages") or []):
        return True
    user = last_user_text(state)
    return any(p.search(user) for p in patterns)