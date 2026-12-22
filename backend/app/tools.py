# pyrefly: ignore[missing-import]
from langchain_tavily import TavilySearch

from .config import MAX_SEARCH_RESULTS, TRUSTED_DOMAINS


def build_search_tool() -> TavilySearch:
    """Tavily search restricted to trusted medical domains via include_domains."""
    return TavilySearch(
        max_results=MAX_SEARCH_RESULTS,
        topic="general",
        include_domains=TRUSTED_DOMAINS,
    )

