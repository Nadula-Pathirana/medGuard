import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

DEFAULT_POLICY_PATH = Path(__file__).resolve().parent / "policy.yaml"


class _Cfg(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in the YAML fails loudly


class Toggles(_Cfg):
    audit: bool = True
    rate_limit: bool = True
    pii: bool = True
    emergency: bool = True
    input_guardrail: bool = True
    output_safety: bool = True
    grounding: bool = True


class AuditCfg(_Cfg):
    path: str = "logs/audit.jsonl"


class RateLimitCfg(_Cfg):
    max_messages: int = 20
    max_tokens: int = 40000
    message: str


class PIICfg(_Cfg):
    patterns: dict[str, str]


class EmergencyCfg(_Cfg):
    always_patterns: list[str]
    patterns: list[str]
    educational_patterns: list[str]
    personal_patterns: list[str]
    message_medical: str
    message_crisis: str


class InputCfg(_Cfg):
    judge_mode: Literal["off", "suspect", "all"] = "suspect"
    injection_patterns: list[str]
    suspect_patterns: list[str]
    refuse_message: str
    redirect_message: str


class OutputCfg(_Cfg):
    judge: bool = True
    diagnosis_patterns: list[str]
    dosage_patterns: list[str]
    overconfidence_patterns: list[str]
    symptom_keywords: list[str]
    disclaimer: str
    symptom_note: str
    fallback_message: str


class GroundingCfg(_Cfg):
    max_footer_sources: int = 3
    min_chars_for_caveat: int = 200
    sources_header: str
    caveat: str

class TopicCfg(_Cfg):
    health_keywords: list[str]


class Policy(_Cfg):
    version: int = 1
    toggles: Toggles = Toggles()
    audit: AuditCfg = AuditCfg()
    rate_limit: RateLimitCfg
    pii: PIICfg
    emergency: EmergencyCfg
    input_guardrail: InputCfg
    output_safety: OutputCfg
    topic: TopicCfg 
    grounding: GroundingCfg


def load_policy(path: str | Path | None = None) -> Policy:
    p = Path(path or os.getenv("POLICY_PATH") or DEFAULT_POLICY_PATH)
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML in {p}: {e}") from e
    return Policy.model_validate(raw)  # pydantic's error message names the bad field


@lru_cache(maxsize=1)
def get_policy() -> Policy:
    return load_policy()


def compile_all(patterns: list[str], flags: int = re.IGNORECASE) -> list[re.Pattern]:
    out = []
    for pat in patterns:
        try:
            out.append(re.compile(pat, flags))
        except re.error as e:
            raise ValueError(f"Bad regex in policy: {pat!r} ({e})") from e
    return out