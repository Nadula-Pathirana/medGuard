import re
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime

from ..policy import PIICfg
from ..utils import text_of
from .base import SafetyState, start, trace_update


class PIIRedaction(AgentMiddleware[SafetyState]):
    """Replaces PII in the user's message with [LABEL] BEFORE the model, the tools, the
    checkpointer (session memory) or the audit log ever see it. Regex-based: it catches
    structured identifiers (email, phone, ID numbers, card numbers) but NOT names or addresses."""

    state_schema = SafetyState

    def __init__(self, cfg: PIICfg):
        super().__init__()
        self.patterns = [(label, re.compile(p)) for label, p in cfg.patterns.items()]

    def before_agent(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        msgs = state.get("messages") or []
        last = msgs[-1] if msgs else None
        if not isinstance(last, HumanMessage):
            return None
        t0 = start()
        text, counts = text_of(last.content), {}
        for label, rx in self.patterns:
            text, n = rx.subn(f"[{label}]", text)
            if n:
                counts[label] = n
        if not counts:
            return trace_update(state, "PIIRedaction", "passed", "", t0)
        detail = ", ".join(f"{k} x{v}" for k, v in counts.items())
        return {
            **trace_update(state, "PIIRedaction", "redacted", detail, t0),
            # Same message id => the add_messages reducer REPLACES the original message.
            "messages": [last.model_copy(update={"content": text})],
        }