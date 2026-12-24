from typing import Any

from langchain.agents.middleware import AgentMiddleware, hook_config
from langgraph.runtime import Runtime

from ..policy import RateLimitCfg
from .base import SafetyState, first_call, short_circuit, start, trace_update


class RateLimit(AgentMiddleware[SafetyState]):
    """Per-session caps on messages and (approximate) model tokens. Counters live in agent state."""

    state_schema = SafetyState

    def __init__(self, cfg: RateLimitCfg):
        super().__init__()
        self.cfg = cfg

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        if not first_call(state):
            return None
        t0 = start()
        count = state.get("msg_count", 0) + 1
        used = state.get("tokens_used", 0)
        if count > self.cfg.max_messages or used >= self.cfg.max_tokens:
            update = short_circuit(
                state, "RateLimit", "blocked", f"{count}/{self.cfg.max_messages} msgs, {used} tokens",
                t0, self.cfg.message, flags={"blocked": True},
            )
            update["msg_count"] = count
            return update
        return {
            **trace_update(state, "RateLimit", "passed", f"{count}/{self.cfg.max_messages} msgs", t0),
            "msg_count": count,
        }

    def after_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        usage = getattr(state["messages"][-1], "usage_metadata", None) or {}
        added = usage.get("total_tokens", 0)  # main-model tokens only (judge calls aren't counted)
        return {"tokens_used": state.get("tokens_used", 0) + added} if added else None