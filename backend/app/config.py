import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

GROQ_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

# Only these sites can be searched. Phase 2's GroundingEnforcer will reuse this list.
TRUSTED_DOMAINS = ["who.int", "cdc.gov", "nhs.uk", "medlineplus.gov"]
MAX_SEARCH_RESULTS = 4

# Phase 2 will use this to run the agent with/without middleware (for the eval).
MIDDLEWARE_ENABLED = os.getenv("MIDDLEWARE_ENABLED", "true").lower() == "true"

ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")]

JUDGE_MODEL = os.getenv("JUDGE_MODEL", "nvidia/nemotron-3.5-super-vl:free")
ENABLE_AUDIT_ENDPOINT = os.getenv("ENABLE_AUDIT_ENDPOINT", "false").lower() == "true"