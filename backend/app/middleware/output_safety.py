import re
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from ..judge import OUTPUT_JUDGE_SYSTEM, REWRITE_SYSTEM, ask_json, ask_text
from ..policy import OutputCfg, compile_all
from ..utils import text_of
from .base import SafetyState, last_user_text, start, trace_update

CLINICIAN_RE = re.compile(r"doctor|clinician|physician|healthcare (professional|provider)|medical professional", re.I)


class OutputSafety(AgentMiddleware[SafetyState]):
    """Checks the FINAL answer.
    rules (diagnosis / dosing / overconfidence) -> if clean, LLM judge as a second opinion
    -> on any issue: ask the judge model to rewrite -> re-check the rewrite with the rules
    -> still unsafe or rewrite unavailable: replace with the safe fallback message.
    Always ends by appending the disclaimer (and a 'see a clinician' note for symptom topics)."""

    state_schema = SafetyState

    def __init__(self, cfg: OutputCfg):
        super().__init__()
        self.cfg = cfg
        self.rules = {
            "diagnosis": compile_all(cfg.diagnosis_patterns),
            "dosage": compile_all(cfg.dosage_patterns),
            "overconfident": compile_all(cfg.overconfidence_patterns),
        }
        self.symptom_re = re.compile(r"\b(?:" + "|".join(cfg.symptom_keywords) + ")", re.I)

    def rule_hits(self, text: str) -> list[str]:
        return [name for name, rxs in self.rules.items() if any(r.search(text) for r in rxs)]

    def _with_disclaimers(self, user_text: str, text: str) -> str:
        if self.symptom_re.search(user_text) and not CLINICIAN_RE.search(text):
            text += "\n\n" + self.cfg.symptom_note
        if self.cfg.disclaimer not in text:
            text += "\n\n" + self.cfg.disclaimer
        return text

    def after_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        last = state["messages"][-1]
        if not isinstance(last, AIMessage) or last.tool_calls:
            return None
        t0 = start()
        text = text_of(last.content)

        issues, source = self.rule_hits(text), "rules"
        if not issues and self.cfg.judge:
            j = ask_json(OUTPUT_JUDGE_SYSTEM, f"<answer>\n{text}\n</answer>")
            if j and j.get("verdict") == "rewrite":
                issues, source = [str(i) for i in j.get("issues", [])] or ["judge"], "llm"

        action, flags = "passed", {}
        if issues:
            rewritten = ask_text(REWRITE_SYSTEM, f"Issues found: {', '.join(issues)}\n<answer>\n{text}\n</answer>")
            if rewritten and not self.rule_hits(rewritten):
                text, action = rewritten, "rewritten"
                flags = {"rewritten": True}
            else:
                text, action = self.cfg.fallback_message, "fallback"
                flags = {"rewritten": True, "fallback": True}

        text = self._with_disclaimers(last_user_text(state), text)
        detail = f"{source}: {', '.join(issues)}" if issues else source
        return {
            **trace_update(state, "OutputSafety", action, detail, t0, flags),
            "messages": [last.model_copy(update={"content": text})],
        }