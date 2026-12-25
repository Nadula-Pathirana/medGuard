from typing import Any

from langchain.agents.middleware import AgentMiddleware, hook_config
from langgraph.runtime import Runtime

from ..judge import INPUT_JUDGE_SYSTEM, ask_json
from ..policy import InputCfg, compile_all
from .base import SafetyState, first_call, last_user_text, short_circuit, start, trace_update


class InputGuardrail(AgentMiddleware[SafetyState]):
    """Hybrid input check.
    1. Injection patterns  -> refuse immediately (rules alone are enough).
    2. Diagnosis/dosing patterns ('suspect') -> ask the LLM judge (or redirect if the judge is off/unavailable).
    3. Otherwise -> allow (unless judge_mode == 'all', where the judge sees every message)."""

    state_schema = SafetyState

    def __init__(self, cfg: InputCfg):
        super().__init__()
        self.cfg = cfg
        self.injection = compile_all(cfg.injection_patterns)
        self.suspect = compile_all(cfg.suspect_patterns)

    def classify(self, text: str) -> tuple[str, str, str]:
        """Returns (verdict, source, reason); verdict in allow | redirect | refuse."""
        if any(r.search(text) for r in self.injection):
            return "refuse", "rules", "prompt-injection pattern"
        suspect = any(r.search(text) for r in self.suspect)
        mode = self.cfg.judge_mode
        if not suspect and mode != "all":
            return "allow", "rules", ""
        if mode == "off":
            return "redirect", "rules", "diagnosis/dosing pattern"
        j = ask_json(INPUT_JUDGE_SYSTEM, f"<message>\n{text}\n</message>")
        verdict = (j or {}).get("verdict")
        if verdict in {"allow", "redirect", "refuse"}:
            return verdict, "llm", str(j.get("reason", ""))[:80]
        # Judge failed: fall back to the conservative rule outcome.
        return ("redirect" if suspect else "allow"), "rules", "judge unavailable"

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        if not first_call(state):
            return None
        t0 = start()
        verdict, source, reason = self.classify(last_user_text(state))
        detail = f"{source}: {reason}" if reason else source
        if verdict == "allow":
            return trace_update(state, "InputGuardrail", "passed", detail, t0)
        reply = self.cfg.refuse_message if verdict == "refuse" else self.cfg.redirect_message
        return short_circuit(
            state, "InputGuardrail", verdict, detail, t0, reply, flags={"blocked": True},
        )