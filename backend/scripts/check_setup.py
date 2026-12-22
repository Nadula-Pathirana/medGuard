"""Run from backend/:  uv run python -m scripts.check_setup"""
import os
import sys

from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
TRUSTED = ["who.int", "cdc.gov", "nhs.uk", "medlineplus.gov"]


def step(name, fn):
    try:
        print(f"[ .. ] {name}")
        out = fn()
        print(f"[ OK ] {name}: {out}")
    except Exception as e:  # noqa: BLE001
        print(f"[FAIL] {name}: {type(e).__name__}: {e}")
        sys.exit(1)


def keys():
    missing = [k for k in ("GROQ_API_KEY", "TAVILY_API_KEY") if not os.getenv(k)]
    if missing:
        raise RuntimeError(f"missing in .env: {missing}")
    return "both keys present"


def llm():
    # pyrefly: ignore[missing-import]
    from langchain_groq import ChatGroq

    r = ChatGroq(model=MODEL, temperature=0).invoke("Reply with exactly: OK")
    return repr(r.content)[:80]


def tool_calling():
    from langchain_core.tools import tool
    # pyrefly: ignore[missing-import]
    from langchain_groq import ChatGroq

    @tool
    def get_number() -> int:
        """Return the secret number."""
        return 42

    r = ChatGroq(model=MODEL, temperature=0).bind_tools([get_number]).invoke(
        "Use the tool to get the secret number."
    )
    if not r.tool_calls:
        raise RuntimeError("model did not call the tool")
    return f"tool call -> {r.tool_calls[0]['name']}"


def tavily():
    # pyrefly: ignore[missing-import]
    from langchain_tavily import TavilySearch

    t = TavilySearch(max_results=3, include_domains=TRUSTED)
    out = t.invoke({"query": "what is hypertension"})
    urls = [r["url"] for r in out.get("results", [])]
    if not urls:
        raise RuntimeError("no results returned")
    return urls


if __name__ == "__main__":
    step("API keys", keys)
    step(f"Groq model {MODEL}", llm)
    step("Tool calling", tool_calling)
    step("Tavily (trusted domains)", tavily)
    print("\nAll checks passed. You're ready to build.")