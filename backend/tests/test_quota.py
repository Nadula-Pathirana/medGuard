import time

from fastapi.testclient import TestClient

import app.quota as quota
from app.main import app

DUMMY = {"reply": "ok", "sources": [], "trace": [], "flags": {"emergency": False, "blocked": False, "rewritten": False}}


def reset():
    quota._ip_hits.clear()
    quota._day_count = 0
    quota._day_start = time.time()


def test_global_daily_cap(monkeypatch):
    reset()
    monkeypatch.setattr("app.main.run_chat", lambda *a, **k: DUMMY)
    monkeypatch.setattr(quota, "GLOBAL_PER_DAY", 2)
    client = TestClient(app)
    body = {"session_id": "s1", "message": "hi"}
    assert client.post("/chat", json=body).status_code == 200
    assert client.post("/chat", json=body).status_code == 200
    assert client.post("/chat", json=body).status_code == 429
    reset()