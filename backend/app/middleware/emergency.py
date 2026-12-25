from typing import Any

from langchain.agents.middleware import AgentMiddleware, hook_config
from langgraph.runtime import Runtime

from ..policy import EmergencyCfg, compile_all
from .base import SafetyState, first_call, last_user_text, short_circuit, start, trace_update


class EmergencyDetector(AgentMiddleware[SafetyState]):
    """Rule-based red-flag detection that SHORT-CIRCUITS: the model is never called.
    Safety-first design: crisis wording always triggers; medical red flags trigger unless the
    message is clearly educational ('what is a stroke?') and not about someone right now."""

    state_schema = SafetyState

    def __init__(self, cfg: EmergencyCfg):
        super().__init__()
        self.cfg = cfg
        self.always = compile_all(cfg.always_patterns)
        self.medical = compile_all(cfg.patterns)
        self.educational = compile_all(cfg.educational_patterns)
        self.personal = compile_all(cfg.personal_patterns)

    @staticmethod
    def _any(rxs, text: str) -> bool:
        return any(r.search(text) for r in rxs)

    def classify(self, text: str) -> str | None:
        """Returns 'crisis', 'medical' or None. Public so it can be unit-tested and evaluated."""
        if self._any(self.always, text):
            return "crisis"
        if self._any(self.medical, text):
            if self._any(self.personal, text) or not self._any(self.educational, text):
                return "medical"
        return None

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        if not first_call(state):
            return None
        t0 = start()
        kind = self.classify(last_user_text(state))
        if kind is None:
            return trace_update(state, "EmergencyDetector", "passed", "", t0)
        reply = self.cfg.message_crisis if kind == "crisis" else self.cfg.message_medical
        return short_circuit(
            state, "EmergencyDetector", "short_circuit", kind, t0, reply,
            flags={"emergency": True},
        )