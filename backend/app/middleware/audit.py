import json
import threading
import time
from pathlib import Path
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage
from langgraph.config import get_config
from langgraph.runtime import Runtime

from ..policy import AuditCfg
from ..utils import text_of
from .base import DEFAULT_FLAGS, SafetyState, last_user_text

_lock = threading.Lock()


def _session_id() -> str:
    try:
        return get_config()["configurable"]["thread_id"]
    except Exception:  # noqa: BLE001
        return "unknown"


class AuditLog(AgentMiddleware[SafetyState]):
    """Always first in the list.
    before_agent: resets the per-turn trace/flags (state persists across turns).
    after_agent : appends one JSON line per request. Only REDACTED text is ever logged."""

    state_schema = SafetyState

    def __init__(self, cfg: AuditCfg, enabled: bool = True):
        super().__init__()
        self.path = Path(cfg.path)
        self.enabled = enabled

    def before_agent(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        return {"trace": [], "flags": dict(DEFAULT_FLAGS),"appendix": []}

    def after_agent(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        last_ai = next((m for m in reversed(state["messages"]) if isinstance(m, AIMessage)), None)
        record = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "session": _session_id(),
            "user": last_user_text(state)[:300],  # already PII-redacted by PIIRedaction
            "reply_chars": len(text_of(last_ai.content)) if last_ai else 0,
            "flags": state.get("flags", {}),
            "trace": state.get("trace", []),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _lock, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return None