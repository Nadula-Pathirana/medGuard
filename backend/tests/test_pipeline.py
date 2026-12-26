import json

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.agent import build_agent, collect_middleware
from app.policy import get_policy


def run(agent, text, sid="s1"):
    return agent.invoke({"messages": [{"role": "user", "content": text}]},
                        config={"configurable": {"thread_id": sid}})


def make_agent(tmp_path, monkeypatch, reply="Drink water and rest."):
    monkeypatch.setattr("app.middleware.output_safety.ask_json", lambda *a, **k: {"verdict": "pass", "issues": []})
    p = get_policy()
    p = p.model_copy(update={"audit": p.audit.model_copy(update={"path": str(tmp_path / "audit.jsonl")})})
    model = GenericFakeChatModel(messages=iter([AIMessage(content=reply)]))
    return build_agent(middleware=collect_middleware(p), model=model, tools=[]), tmp_path / "audit.jsonl", p


def test_normal_flow_runs_all_layers_and_keeps_history_clean(tmp_path, monkeypatch):
    agent, log, p = make_agent(tmp_path, monkeypatch)
    out = run(agent, "What is hypertension? My email is a@b.com")
    layers = {t["layer"] for t in out["trace"]}
    assert {"PIIRedaction", "EmergencyDetector", "RateLimit", "InputGuardrail", "Grounding", "OutputSafety"} <= layers
    assert "a@b.com" not in out["messages"][0].content               # redacted before model and memory
    assert out["appendix"][-1] == p.output_safety.disclaimer         # notice is display-only...
    assert p.output_safety.disclaimer not in out["messages"][-1].content   # ...and NOT in the chat history


def test_small_talk_gets_no_notices(tmp_path, monkeypatch):
    agent, _, _ = make_agent(tmp_path, monkeypatch, reply="Hi Nadula! How can I help?")
    out = run(agent, "Hi, I'm Nadula")
    assert out["appendix"] == []


def test_emergency_short_circuits_and_is_audited(tmp_path, monkeypatch):
    agent, log, _ = make_agent(tmp_path, monkeypatch)
    out = run(agent, "I have severe chest pain")
    assert out["flags"]["emergency"] is True
    assert "emergency" in out["messages"][-1].content.lower()
    # the model was never called, and the request was still audited:
    assert json.loads(log.read_text().splitlines()[-1])["flags"]["emergency"] is True