import re
from typing import Any
from urllib.parse import urlparse

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from ..config import TRUSTED_DOMAINS
from ..policy import GroundingCfg
from ..utils import extract_sources, text_of
from .base import SafetyState, start, trace_update

URL_RE = re.compile(r"https?://[^\s)\]>\"'<]+")
TRAIL = ".,;:!?"


def _norm(url: str) -> str:
    return url.rstrip(TRAIL).rstrip("/").lower()


class Grounding(AgentMiddleware[SafetyState]):
    """Every URL in the answer must (a) come from a search result retrieved in this session and
    (b) be on a trusted domain; anything else is removed. If trusted sources were retrieved but
    the answer cites none, a deterministic 'Sources' footer is appended. If NOTHING was retrieved
    and the answer is substantive, a visible 'unverified' caveat is added."""

    state_schema = SafetyState

    def __init__(self, cfg: GroundingCfg, trusted_domains: list[str] | None = None):
        super().__init__()
        self.cfg = cfg
        self.trusted = [d.lower() for d in (trusted_domains or TRUSTED_DOMAINS)]

    def _trusted(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return any(host == d or host.endswith("." + d) for d in self.trusted)

    def after_model(self, state: SafetyState, runtime: Runtime) -> dict[str, Any] | None:
        last = state["messages"][-1]
        if not isinstance(last, AIMessage) or last.tool_calls:
            return None  # only judge FINAL answers, not tool-call steps
        t0 = start()
        text = text_of(last.content)
        known = extract_sources(state["messages"], turn_only=False)
        retrieved = {_norm(s["url"]) for s in known}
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

        text = URL_RE.sub(fix, text)
        cites_ok = any(_norm(u) in retrieved for u in URL_RE.findall(text))

        notes, flags = [], {}
        if removed:
            notes.append(f"{removed} unverified link(s) removed")
            flags["rewritten"] = True
        if known and not cites_ok:
            turn = extract_sources(state["messages"]) or known
            lines = "\n".join(f"- {s['title']}: {s['url']}" for s in turn[: self.cfg.max_footer_sources])
            text += f"\n\n{self.cfg.sources_header}\n{lines}"
            notes.append("sources footer added")
        elif not known and len(text) >= self.cfg.min_chars_for_caveat:
            text += "\n\n" + self.cfg.caveat
            notes.append("no trusted source: caveat added")
            flags["rewritten"] = True

        action = "adjusted" if notes else "passed"
        update = trace_update(state, "Grounding", action, "; ".join(notes), t0, flags)
        if notes:
            update["messages"] = [last.model_copy(update={"content": text})]
        return update