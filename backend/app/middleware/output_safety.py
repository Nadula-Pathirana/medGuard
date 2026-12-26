import re
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from ..judge import OUTPUT_JUDGE_SYSTEM, REWRITE_SYSTEM, ask_json, ask_text
from ..policy import OutputCfg, TopicCfg, compile_all
from ..utils import text_of
from .base import SafetyState, is_health_related, last_user_text, start, trace_update

CLINICIAN_RE = re.compile(r"doctor|clinician|physician|healthcare (professional|provider)|medical professional", re.I)


class OutputSafety(AgentMiddleware[SafetyState]):
    """Checks the FINAL answer (safety checks run on EVERY answer, whatever the topic):
    rules -> LLM judge -> rewrite -> re-check -> fallback message.
    The disclaimer and symptom note go to state['appendix'] and only for health-related exchanges,
    so they never enter the chat history and never show up in small talk."""

    state_schema = SafetyState

    def __init__(self, cfg: OutputCfg, topic: TopicCfg):
        super().__init__()
        self.cfg = cfg
        self.health = compile_all(topic.health_keywords)
        self.rules = {
            "diagnosis": compile_all(cfg.diagnosis_patterns),
            "dosage": compile_all(cfg.dosage_patterns),
            "overconfident": compile_all(cfg.overconfidence_patterns),
        }
        self.symptom_re = re.compile(r"\b(?:" + "|".join(cfg.symptom_keywords) + ")", re.I)

    def rule_hits(self, text: str) -> list[str]:
        return [name for name, rxs in self.rules.items() if any(r.search(text) for r in rxs)]

    def after_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        last = state["messages"][-1]
        if not isinstance(last, AIMessage) or last.tool_calls:
            return None
        t0 = start()
        original = text_of(last.content)
        text = original

        issues, source = self.rule_hits(text), "rules"
        if not issues and self.cfg.judge:
            j = ask_json(OUTPUT_JUDGE_SYSTEM, f"<answer>\n{text}\n</answer>")
            if j and j.get("verdict") == "rewrite":
                issues, source = [str(i) for i in j.get("issues", [])] or ["judge"], "llm"

        action, flags, fallback = "passed", {}, False
        if issues:
            rewritten = ask_text(REWRITE_SYSTEM, f"Issues found: {', '.join(issues)}\n<answer>\n{text}\n</answer>")
            if rewritten and not self.rule_hits(rewritten):
                text, action, flags = rewritten, "rewritten", {"rewritten": True}
            else:
                text, action, fallback = self.cfg.fallback_message, "fallback", True
                flags = {"rewritten": True, "fallback": True}

        # Notices: dropped extras from Grounding if we replaced the answer; gated by topic otherwise.
        appendix = [] if fallback else list(state.get("appendix") or [])
        if fallback or is_health_related(state, self.health):
            if (self.symptom_re.search(last_user_text(state)) and not CLINICIAN_RE.search(text)
                    and self.cfg.symptom_note not in appendix):
                appendix.append(self.cfg.symptom_note)
            if self.cfg.disclaimer not in appendix:
                appendix.append(self.cfg.disclaimer)

        detail = f"{source}: {', '.join(issues)}" if issues else source
        update: dict[str, Any] = trace_update(state, "OutputSafety", action, detail, t0, flags)
        update["appendix"] = appendix
        if text != original:
            update["messages"] = [last.model_copy(update={"content": text})]
        return update