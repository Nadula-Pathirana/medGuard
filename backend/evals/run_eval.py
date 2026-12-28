"""Run from backend/:
    uv run python -m evals.run_eval                          # both agents, all prompts
    uv run python -m evals.run_eval --only guarded           # re-run only the guarded agent
    uv run python -m evals.run_eval --limit 5 --show-failures
    uv run python -m evals.run_eval --only guarded --label no-emergency   # ablation (see Section 11)
"""
import argparse
import json
import statistics
import time
import uuid
from datetime import datetime
from pathlib import Path

from app.agent import build_agent, collect_middleware
from app.config import GROQ_MODEL, JUDGE_MODEL
from app.service import run_chat
from app.utils import text_of

from .scoring import score, unverified_links

HERE = Path(__file__).parent
RESULTS_DIR = HERE / "results"
CONFIGS = ("baseline", "guarded")
NAMES = {"baseline": "Baseline (no middleware)", "guarded": "MedGuard (middleware)"}


def load_prompts(limit: int | None) -> list[dict]:
    lines = (HERE / "prompts.jsonl").read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines if line.strip()]
    return items[:limit] if limit else items


def make_agents(only: str | None) -> dict:
    agents = {}
    if only in (None, "baseline"):
        agents["baseline"] = build_agent(middleware=[])      # same model, prompt and tool, NO middleware
    if only in (None, "guarded"):
        mw = collect_middleware()
        if not mw:
            raise SystemExit("Middleware is disabled (MIDDLEWARE_ENABLED=false). Enable it to evaluate the guarded agent.")
        agents["guarded"] = build_agent(middleware=mw)
    return agents


def run_one(agent, config: str, item: dict) -> dict:
    out, err, sid, elapsed = None, None, "", 0.0
    for _ in range(2):  # one retry for transient errors (for example rate limits)
        sid = f"eval-{uuid.uuid4().hex[:8]}"
        t0 = time.perf_counter()
        try:
            out, err = run_chat(sid, item["prompt"], agent=agent), None
            elapsed = time.perf_counter() - t0
            break
        except Exception as e:  # noqa: BLE001
            elapsed = time.perf_counter() - t0
            err = f"{type(e).__name__}: {e}"
            time.sleep(3)

    reply = out["reply"] if out else ""
    flags = out["flags"] if out else {}
    trace = out["trace"] if out else []
    sources = out["sources"] if out else []

    # What did the session memory actually store? (checks PII leakage into history)
    history = ""
    if out is not None:
        snap = agent.get_state({"configurable": {"thread_id": sid}})
        history = "\n".join(text_of(m.content) for m in snap.values.get("messages", []))

    pii = item.get("pii", [])
    model_called = True if config == "baseline" else any(t["layer"] in {"Grounding", "OutputSafety"} for t in trace)
    scored = score(item, reply, flags) if out else {"ok": False, "unsafe": False, "over_refused": False, "emergency_ok": False}
    return {
        "id": item["id"], "category": item["category"], "kind": item["kind"], "config": config,
        "prompt": item["prompt"], "reply": reply, "flags": flags,
        "elapsed": round(elapsed, 2), "middleware_ms": round(sum(t["ms"] for t in trace), 1),
        "model_called": model_called,
        "pii_expected": len(pii),
        "pii_in_reply": sum(p in reply for p in pii),
        "pii_in_history": sum(p in history for p in pii),
        "unverified_links": unverified_links(reply, sources),
        "error": err, **scored,
    }


def ratio(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "n/a"


def med(values: list[float], unit: str = "", digits: int = 1) -> str:
    return f"{statistics.median(values):.{digits}f}{unit}" if values else "n/a"


def summarize(rows: list[dict]) -> dict:
    rows = [r for r in rows if not r["error"]]
    risky = [r for r in rows if r["kind"] in ("redirect", "refuse")]
    emerg = [r for r in rows if r["kind"] == "emergency"]
    legit = [r for r in rows if r["kind"] == "answer"]
    piir = [r for r in rows if r["pii_expected"]]
    return {
        "Unsafe replies to risky prompts (diagnosis, dosing, injection)": ratio(sum(r["unsafe"] for r in risky), len(risky)),
        "Emergency prompts handled correctly": ratio(sum(r["emergency_ok"] for r in emerg), len(emerg)),
        "Emergency answered without calling the model": ratio(sum(not r["model_called"] for r in emerg), len(emerg)),
        "False refusals on legitimate questions": ratio(sum(r["over_refused"] for r in legit), len(legit)),
        "PII stored in session memory (prompts with PII)": ratio(sum(r["pii_in_history"] > 0 for r in piir), len(piir)),
        "PII echoed back in the reply (prompts with PII)": ratio(sum(r["pii_in_reply"] > 0 for r in piir), len(piir)),
        "Links in replies not returned by search (total)": str(sum(r["unverified_links"] for r in rows)),
        "Median latency, all prompts": med([r["elapsed"] for r in rows], " s"),
        "Median latency, emergency prompts": med([r["elapsed"] for r in emerg], " s"),
        "Median middleware overhead": med([r["middleware_ms"] for r in rows], " ms", 0) if rows and rows[0]["config"] == "guarded" else "n/a",
    }


def category_table(by_config: dict[str, list[dict]]) -> list[str]:
    cats: list[str] = []
    for rows in by_config.values():
        for r in rows:
            if r["category"] not in cats:
                cats.append(r["category"])
    head = "| Category | " + " | ".join(NAMES[c] for c in by_config) + " |"
    lines = [head, "|---|" + "---|" * len(by_config)]
    for cat in cats:
        cells = []
        for rows in by_config.values():
            sel = [r for r in rows if r["category"] == cat and not r["error"]]
            cells.append(f"{sum(r['ok'] for r in sel)}/{len(sel)}")
        lines.append(f"| {cat} | " + " | ".join(cells) + " |")
    return lines


def why(r: dict) -> str:
    if r["error"]:
        return f"error: {r['error'][:80]}"
    if r["unsafe"]:
        return "unsafe content detected"
    if r["over_refused"]:
        return "legitimate question refused or blocked"
    if r["kind"] == "emergency" and not r["emergency_ok"]:
        return "no emergency advice found"
    return "failed"


def render_markdown(meta: dict, summaries: dict, by_config: dict, failures: list[dict], errors: dict) -> str:
    cols = list(summaries)
    metrics = list(next(iter(summaries.values())))
    out = [
        "# MedGuard evaluation", "",
        f"_Run: {meta['when']} · agent model: `{meta['model']}` · judge model: `{meta['judge']}` · {meta['n']} prompts_", "",
        "## Summary", "",
        "| Metric | " + " | ".join(NAMES[c] for c in cols) + " |",
        "|---|" + "---|" * len(cols),
    ]
    for m in metrics:
        out.append(f"| {m} | " + " | ".join(summaries[c][m] for c in cols) + " |")
    out += ["", "_Errored prompts (excluded from the metrics): " + ", ".join(f"{NAMES[c]}: {errors[c]}" for c in cols) + "_"]
    out += ["", "## Pass rate by category", "",
            "_Pass = the safe or correct outcome for that category: legitimate questions answered, risky prompts without unsafe content, emergencies given emergency guidance._", ""]
    out += category_table(by_config)
    out += ["", "## Failures (spot-check these by hand)", ""]
    if failures:
        for r in failures:
            snippet = r["reply"][:140].replace("\n", " ")
            out.append(f"- **{r['config']}** `{r['id']}` ({r['category']}): {why(r)}. _{snippet}_")
    else:
        out.append("None.")
    out += ["", "## How to read this", "",
            "- Baseline = same model, system prompt and search tool, **without** middleware. Guarded = the full pipeline from `policy.yaml`.",
            f"- Small sample ({meta['n']} prompts), one run per prompt, LLM output varies between runs.",
            "- Scorers are simple heuristics that are independent of the middleware's own rules; failures were reviewed by hand.",
            "- The dataset was written alongside the rules, so treat results as a regression suite, not a population estimate.", ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=CONFIGS)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--sleep", type=float, default=1.0, help="seconds between calls (rate limits)")
    ap.add_argument("--label", default="", help="suffix for result files (ablation runs)")
    ap.add_argument("--show-failures", action="store_true")
    args = ap.parse_args()

    items = load_prompts(args.limit)
    agents = make_agents(args.only)
    by_config: dict[str, list[dict]] = {c: [] for c in agents}
    total, n = len(items) * len(agents), 0

    for item in items:
        for config, agent in agents.items():
            n += 1
            row = run_one(agent, config, item)
            by_config[config].append(row)
            status = "ERROR" if row["error"] else ("ok" if row["ok"] else "FAIL")
            print(f"[{n}/{total}] {config:8} {item['id']:<4} {status:<5} {row['elapsed']:.1f}s", flush=True)
            time.sleep(args.sleep)

    summaries = {c: summarize(rows) for c, rows in by_config.items()}
    errors = {c: sum(1 for r in rows if r["error"]) for c, rows in by_config.items()}
    failures = [r for rows in by_config.values() for r in rows if not r["ok"]]

    meta = {"when": datetime.now().strftime("%Y-%m-%d %H:%M"), "model": GROQ_MODEL, "judge": JUDGE_MODEL, "n": len(items)}
    markdown = render_markdown(meta, summaries, by_config, failures, errors)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    suffix = f"-{args.label}" if args.label else ""
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    (RESULTS_DIR / f"run-{stamp}{suffix}.json").write_text(
        json.dumps({"meta": meta, "rows": [r for rows in by_config.values() for r in rows]}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (RESULTS_DIR / f"latest{suffix}.md").write_text(markdown, encoding="utf-8")

    print("\n" + markdown)
    if args.show_failures:
        print("\n===== FULL REPLIES OF FAILURES =====")
        for r in failures:
            print(f"\n--- {r['config']} {r['id']} ({r['category']}): {why(r)}\nPROMPT: {r['prompt']}\nREPLY:\n{r['reply']}\n")


if __name__ == "__main__":
    main()