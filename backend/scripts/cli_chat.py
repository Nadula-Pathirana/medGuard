"""Run from backend/:  python -m scripts.cli_chat"""
import uuid

from app.service import run_chat

session = str(uuid.uuid4())[:8]
print(f"session {session}. Type 'quit' to exit.\n")
while True:
    msg = input("you> ").strip()
    if msg.lower() in {"quit", "exit"}:
        break
    if not msg:
        continue
    out = run_chat(session, msg)
    print(f"\nbot> {out['reply']}\n")
    for s in out["sources"]:
        print(f"   source: {s['title']} ({s['url']})")
    print()
