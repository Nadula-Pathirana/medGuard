from functools import lru_cache

from langchain.agents import create_agent
# pyrefly: ignore[missing-import]
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver

from .config import GROQ_MODEL, MIDDLEWARE_ENABLED
from .middleware import (
    AuditLog, EmergencyDetector, Grounding, InputGuardrail, OutputSafety, PIIRedaction, RateLimit,
)
from .policy import Policy, get_policy
from .prompts import SYSTEM_PROMPT
from .tools import build_search_tool


def collect_middleware(policy: Policy | None = None) -> list:
    """List order = REQUEST order for before_* hooks.
    after_* hooks run in REVERSE order, so OutputSafety is listed BEFORE Grounding:
    on the way back the answer is grounded first, then safety-checked and given its disclaimer."""
    if not MIDDLEWARE_ENABLED:
        return []
    p = policy or get_policy()
    t = p.toggles
    mw: list = [AuditLog(p.audit, enabled=t.audit)]  # always present: also resets the per-turn trace
    if t.pii:
        mw.append(PIIRedaction(p.pii))
    if t.emergency:
        mw.append(EmergencyDetector(p.emergency))  # before RateLimit: emergencies are never rate-limited
    if t.rate_limit:
        mw.append(RateLimit(p.rate_limit))
    if t.input_guardrail:
        mw.append(InputGuardrail(p.input_guardrail))
    if t.output_safety:
        mw.append(OutputSafety(p.output_safety, p.topic))
    if t.grounding:
        mw.append(Grounding(p.grounding, p.topic))
    return mw


def build_agent(middleware: list | None = None, model=None, tools: list | None = None):
    """middleware=None -> from policy; middleware=[] -> the unsafe baseline (used by the Phase 4 eval).
    model/tools can be overridden for tests."""
    model = model or ChatGroq(model=GROQ_MODEL, temperature=0.2, max_retries=2)
    tools = [build_search_tool()] if tools is None else tools
    return create_agent(
        model=model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        middleware=collect_middleware() if middleware is None else middleware,
        checkpointer=InMemorySaver(),
    )


@lru_cache(maxsize=1)
def get_agent():
    """Singleton: the in-memory checkpointer must live as long as the server process."""
    return build_agent()