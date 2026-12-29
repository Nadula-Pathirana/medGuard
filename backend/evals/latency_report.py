"""Run from backend/:  uv run python -m evals.latency_report [path/to/run-....json]
Fair latency comparison: only prompts that reached the model in the guarded run, same prompts for both agents."""
import json
import statistics
import sys
from pathlib import Path

RESULTS = Path(__file__).parent / "results"


def med(values: list[float], unit: str = " s", digits: int = 1) -> str:
    return f"{statistics.median(values):.{digits}f}{unit}" if values else "n/a"


def main() -> None:
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        path = max(RESULTS.glob("run-*.json"), key=lambda p: p.stat().st_mtime)
    rows = [r for r in json.loads(path.read_text(encoding="utf-8"))["rows"] if not r["error"]]
    print(f"Source: {path.name}\n")

    reached = {r["id"] for r in rows if r["config"] == "guarded" and r["model_called"]}
    total_guarded = sum(1 for r in rows if r["config"] == "guarded")
    print(f"Prompts that reached the model in the guarded run: {len(reached)}/{total_guarded}")

    for config in ("baseline", "guarded"):
        sel = [r for r in rows if r["config"] == config and r["id"] in reached]
        print(f"{config:9} median latency on those same prompts: {med([r['elapsed'] for r in sel])}")

    overhead = [r["middleware_ms"] for r in rows if r["config"] == "guarded" and r["id"] in reached]
    print(f"guarded   median middleware overhead on those prompts: {med(overhead, ' ms', 0)}")


if __name__ == "__main__":
    main()