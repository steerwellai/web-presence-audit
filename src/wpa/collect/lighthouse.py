"""Lighthouse lab runs, pinned to the version the first audit used.

Lab numbers depend on the machine. Two rules follow from an early re-audit, when a machine
running about twice as slow made an unchanged site drop from 88 to 65:
  * subject and benchmark are run alternately in the same session, so they compare to
    each other fairly even when they cannot be compared to a previous audit;
  * every run's `environment.benchmarkIndex` is recorded, and `comparability()` says
    whether this session's machine speed is close enough to the previous audit's.
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
from pathlib import Path

VERSION = "12.8.2"
TOLERANCE = 0.25     # benchmarkIndex may differ by this fraction before runs stop being comparable


def run_once(url: str, out: Path, desktop: bool = False) -> dict:
    cmd = ["npx", "--yes", f"lighthouse@{VERSION}", url, "--output=json", f"--output-path={out}", "--quiet",
           "--chrome-flags=--headless=new --no-sandbox"]
    if desktop:
        cmd.append("--preset=desktop")
    from wpa.render import pdf
    env = dict(os.environ)
    if pdf.find_chrome():
        env["CHROME_PATH"] = pdf.find_chrome()      # the same Chrome `wpa doctor` reported
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300, env=env)
    return summarise(json.loads(out.read_text()))


def summarise(lh: dict) -> dict:
    cat = lambda k: round(lh["categories"][k]["score"] * 100) if lh["categories"].get(k, {}).get("score") is not None else None
    au = lh["audits"]
    return dict(
        fetch_time=lh.get("fetchTime"), form_factor=lh["configSettings"]["formFactor"],
        benchmark_index=round(lh["environment"]["benchmarkIndex"]),
        performance=cat("performance"), accessibility=cat("accessibility"), best_practices=cat("best-practices"), seo=cat("seo"),
        lcp_s=round(au["largest-contentful-paint"]["numericValue"] / 1000, 2),
        tbt_ms=round(au["total-blocking-time"]["numericValue"]),
        weight_kb=round(au["total-byte-weight"]["numericValue"] / 1024),
        ttfb_ms=round(au["server-response-time"]["numericValue"]) if "server-response-time" in au else None,
    )


def collect(sites: dict[str, str], out: Path, runs: int = 3) -> dict:
    """sites: {key: url}. Mobile `runs` times per site (interleaved), then desktop once each."""
    out.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict[str, list]] = {k: {"mobile": [], "desktop": []} for k in sites}
    for i in range(1, runs + 1):
        for k, url in sites.items():
            results[k]["mobile"].append(run_once(url, out / f"{k}_mobile_{i}.json"))
    for k, url in sites.items():
        results[k]["desktop"].append(run_once(url, out / f"{k}_desktop.json", desktop=True))
    summary = {"lighthouse": VERSION, "runs": runs, "sites": {}}
    for k, r in results.items():
        med = {}
        for field in ("performance", "accessibility", "best_practices", "seo", "lcp_s", "tbt_ms", "weight_kb", "ttfb_ms"):
            vals = [x[field] for x in r["mobile"] if x[field] is not None]
            med[field] = statistics.median(vals) if vals else None
        summary["sites"][k] = {"mobile_median": med, "mobile_runs": r["mobile"], "desktop": r["desktop"][0]}
    idx = [x["benchmark_index"] for r in results.values() for x in r["mobile"] + r["desktop"]]
    summary["benchmark_index_median"] = statistics.median(idx)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    return summary


def previous_index(prev_evidence: Path) -> float | None:
    """The previous audit's machine speed: its summary, else any raw Lighthouse JSON in its evidence."""
    s = prev_evidence / "lighthouse" / "summary.json"
    if s.exists():
        return json.loads(s.read_text()).get("benchmark_index_median")
    idx = []
    for f in prev_evidence.rglob("*.json"):
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        if isinstance(d, dict) and "environment" in d and "benchmarkIndex" in d.get("environment", {}):
            idx.append(d["environment"]["benchmarkIndex"])
    return statistics.median(idx) if idx else None


def comparability(current: float, previous: float | None) -> str | None:
    """None when comparable; otherwise the note the report should carry."""
    if previous is None:
        return None
    ratio = current / previous
    if abs(1 - ratio) <= TOLERANCE:
        return None
    return (f"Lighthouse performance is <b>not comparable</b> with the previous audit: this machine's CPU benchmark was "
            f"{current:.0f} against {previous:.0f} ({ratio:.0%} of it). Compare the subject with the benchmark measured in the "
            f"same session instead, and do not change the speed score on lab performance numbers alone.")
