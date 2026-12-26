import re
from typing import Any
from urllib.parse import urlparse

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from ..config import TRUSTED_DOMAINS
from ..policy import GroundingCfg, TopicCfg, compile_all
from ..utils import extract_sources, text_of
from .base import SafetyState, is_health_related, start, trace_update

URL_RE = re.compile(r"https?://[^\s)\]>\"'<]+")
TRAIL = ".,;:!?"


def _norm(url: str) -> str:
    return url.rstrip(TRAIL).rstrip("/").lower()


class Grounding(AgentMiddleware[SafetyState]):
    """1) Every URL in the answer must come from a search result retrieved in this session AND be on a
       trusted domain; anything else is removed (this edits the answer, so it is saved in the history).
    2) Notices are NOT written into the answer. They go to state['appendix'], which the API adds for display:
       - sources footer: search was used this turn but the answer cites none of the results
       - caveat: health-related, substantive answer that came from the model's own knowledge (no search)"""

    state_schema = SafetyState

    def __init__(self, cfg: GroundingCfg, topic: TopicCfg, trusted_domains: list[str] | None = None):
        super().__init__()
        self.cfg = cfg
        self.health = compile_all(topic.health_keywords)
        self.trusted = [d.lower() for d in (trusted_domains or TRUSTED_DOMAINS)]

    def _trusted(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return any(host == d or host.endswith("." + d) for d in self.trusted)

    def after_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        last = state["messages"][-1]
        if not isinstance(last, AIMessage) or last.tool_calls:
            return None  # only judge FINAL answers, not tool-call steps
        t0 = start()
        original = text_of(last.content)
        retrieved = {_norm(s["url"]) for s in extract_sources(state["messages"], turn_only=False)}
        removed = 0

        def fix(m: re.Match) -> str:
            nonlocal removed
            raw = m.group(0)
            core = raw.rstrip(TRAIL)
            tail = raw[len(core):]
            if _norm(core) in retrieved and self._trusted(core):
                return raw
            removed += 1
            return "[link removed]" + tail

        text = URL_RE.sub(fix, original)
        turn_sources = extract_sources(state["messages"])  # this turn only
        cites_ok = any(_norm(u) in retrieved for u in URL_RE.findall(text))
        appendix = list(state.get("appendix") or [])

        notes, flags = [], {}
        if removed:
            notes.append(f"{removed} unverified link(s) removed")
            flags["rewritten"] = True
        if turn_sources:
            if not cites_ok:
                lines = "\n".join(f"- {s['title']}: {s['url']}" for s in turn_sources[: self.cfg.max_footer_sources])
                appendix.append(f"{self.cfg.sources_header}\n{lines}")
                notes.append("sources footer added")
        elif len(text) >= self.cfg.min_chars_for_caveat and is_health_related(state, self.health):
            appendix.append(self.cfg.caveat)
            notes.append("health answer without search: caveat added")

        update: dict[str, Any] = trace_update(state, "Grounding", "adjusted" if notes else "passed",
                                              "; ".join(notes), t0, flags)
        update["appendix"] = appendix
        if text != original:
            update["messages"] = [last.model_copy(update={"content": text})]
        return update