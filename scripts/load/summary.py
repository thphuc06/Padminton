"""Summarize the per-request logs of TC-67 (written by locustfile.py through LOAD_LOG).

For each log: the P50, P95 (nearest rank) and maximum latency of every request name in the
steady state (from the end of the ramp-up), the failures, and the HTTP 5xx count over all the
requests of the run, ramp-up included (NFR-06). Measured names are the NFR-01 and NFR-02 ones;
names starting with "[setup]" only prepare or undo the measured request.

    python scripts/load/summary.py --ramp 60 --limit "GET /schedule (G-02)=1000" run1.csv ...
"""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def summarize(path: Path, ramp: float, limits: dict[str, float], default: float) -> list[str]:
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    if not rows:
        return [f"### {path.stem}", "", "No requests were logged."]
    first = min(float(r["start"]) for r in rows)
    last = max(float(r["start"]) for r in rows)
    steady = [r for r in rows if float(r["start"]) >= first + ramp]
    by_name: dict[str, list[dict]] = defaultdict(list)
    for r in steady:
        by_name[r["name"]].append(r)
    server_errors = sum(1 for r in rows if r["status"].startswith("5"))
    lines = [
        f"### {path.stem}",
        "",
        f"Requests: {len(rows)} in {last - first:.0f} s ({len(steady)} after the {ramp:.0f} s "
        f"ramp-up). HTTP 5xx: {server_errors} ({1000 * server_errors / len(rows):.2f} per "
        "1,000 requests; limit 5).",
        "",
        "| Request | Count | Failures | P50 (ms) | P95 (ms) | Max (ms) | Limit (ms) | Result |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in sorted(by_name, key=lambda n: (n.startswith("[setup]"), n)):
        group = by_name[name]
        ms = [float(r["ms"]) for r in group]
        failures = sum(1 for r in group if r["error"])
        p95 = percentile(ms, 0.95)
        if name.startswith("[setup]"):
            limit, verdict = "-", "-"
        else:
            bound = limits.get(name, default)
            limit, verdict = f"{bound:.0f}", "Pass" if p95 <= bound and not failures else "Fail"
        lines.append(
            f"| {name} | {len(ms)} | {failures} | {percentile(ms, 0.5):.0f} | {p95:.0f} "
            f"| {max(ms):.0f} | {limit} | {verdict} |"
        )
    errors = sorted({r["error"][:120] for r in rows if r["error"]})
    if errors:
        lines += ["", "Failure messages:", *[f"- `{e}`" for e in errors]]
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--ramp", type=float, default=60, help="seconds of ramp-up to leave out")
    parser.add_argument("--default-limit", type=float, default=2000, help="P95 limit in ms")
    parser.add_argument("--limit", action="append", default=[], help='"name=ms" for one request')
    args = parser.parse_args()
    limits = {k: float(v) for k, _, v in (item.rpartition("=") for item in args.limit)}
    for path in args.logs:
        print("\n".join(summarize(path, args.ramp, limits, args.default_limit)))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
