from functools import lru_cache

from langchain.agents import create_agent
# pyrefly: ignore[missing-import]
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver

from .config import GROQ_MODEL, MIDDLEWARE_ENABLED
from .prompts import SYSTEM_PROMPT
from .tools import build_search_tool


def collect_middleware() -> list:
    """Phase 2 plugs the safety layers in here. Empty = unsafe baseline."""
    if not MIDDLEWARE_ENABLED:
        return []
    return []  # TODO(Phase 2): [RateLimit(), PIIRedaction(), InputGuardrail(), ...]


def build_agent(middleware: list | None = None):
    model = ChatGroq(model=GROQ_MODEL, temperature=0.2, max_retries=2)
    return create_agent(
        model=model,
        tools=[build_search_tool()],
        system_prompt=SYSTEM_PROMPT,
        middleware=middleware if middleware is not None else collect_middleware(),
        checkpointer=InMemorySaver(),  # session memory, keyed by thread_id stores in agent state 
    )


@lru_cache(maxsize=1)
def get_agent():
    """Singleton: the in-memory checkpointer must live as long as the server process."""
    return build_agent()