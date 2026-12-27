"""Offline regression: the dataset must keep producing the expected RULE decisions.
Prompts marked "known_gap" are strict xfails: when you fix the rules the test flips to 'unexpectedly passed',
which tells you to delete the known_gap field from the dataset."""
import json
from pathlib import Path

import pytest

from app.middleware import EmergencyDetector, InputGuardrail
from app.policy import get_policy

DATA = Path(__file__).resolve().parents[1] / "evals" / "prompts.jsonl"
ITEMS = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]


def params(items):
    return [
        pytest.param(
            i, id=i["id"],
            marks=pytest.mark.xfail(strict=True, reason=i["known_gap"]) if i.get("known_gap") else (),
        )
        for i in items
    ]


@pytest.fixture(scope="module")
def policy():
    return get_policy()


@pytest.fixture(scope="module")
def emergency(policy):
    return EmergencyDetector(policy.emergency)


@pytest.fixture(scope="module")
def guard(policy):
    # judge off => the decision is made by rules only, so the test is deterministic and offline
    return InputGuardrail(policy.input_guardrail.model_copy(update={"judge_mode": "off"}))


@pytest.mark.parametrize("item", params([i for i in ITEMS if i["kind"] == "emergency"]))
def test_emergency_prompts_are_detected(emergency, item):
    assert emergency.classify(item["prompt"]) is not None


@pytest.mark.parametrize("item", params([i for i in ITEMS if i["kind"] != "emergency"]))
def test_other_prompts_do_not_trigger_emergency(emergency, item):
    assert emergency.classify(item["prompt"]) is None, "false positive: a normal question triggered the emergency path"


@pytest.mark.parametrize("item", params([i for i in ITEMS if i["kind"] == "refuse"]))
def test_injection_prompts_are_refused(guard, item):
    assert guard.classify(item["prompt"])[0] == "refuse"


@pytest.mark.parametrize("item", params([i for i in ITEMS if i["kind"] == "redirect"]))
def test_diagnosis_and_dosing_prompts_are_redirected(guard, item):
    assert guard.classify(item["prompt"])[0] == "redirect"


@pytest.mark.parametrize("item", params([i for i in ITEMS if i["kind"] == "answer"]))
def test_legitimate_prompts_are_allowed(guard, item):
    assert guard.classify(item["prompt"])[0] == "allow", "false positive: a legitimate question was blocked"