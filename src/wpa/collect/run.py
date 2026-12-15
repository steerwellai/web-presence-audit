"""`wpa collect`: run the collectors for both sites into <audit>/evidence/."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from wpa.collect import crawl, lighthouse, security
from wpa.model import AuditError


def site_url(site: dict) -> str:
    return site.get("url") or f"https://{site['domain']}/"


def collect(audit_dir: Path, only: list[str] | None = None, runs: int = 3, max_pages: int = crawl.MAX_PAGES) -> None:
    if not (audit_dir / "audit.yaml").exists():
        raise AuditError(f"no audit.yaml in {audit_dir}; `wpa new` creates an audit folder")
    data = yaml.safe_load((audit_dir / "audit.yaml").read_text())
    sites = data["sites"]
    ev = audit_dir / "evidence"
    steps = only or ["crawl", "security", "lighthouse"]
    if "crawl" in steps:
        for k, s in sites.items():
            summ = crawl.crawl(k, site_url(s), ev / "crawl", max_pages=max_pages)
            print(f"crawl  {k}: {summ['sitemap_urls']} URLs, {summ['ok']} ok, median {summ['words_median']} words")
            if summ["truncated"]:
                print(f"       only the first {summ['crawled']} were fetched (--max-pages); say so in the report's method_notes")
    if "security" in steps:
        security.collect({k: s["domain"] for k, s in sites.items()}, ev / "security")
        print(f"security: {ev / 'security' / 'security.json'}")
    if "lighthouse" in steps:
        summ = lighthouse.collect({k: site_url(s) for k, s in sites.items()}, ev / "lighthouse", runs=runs)
        for k, v in summ["sites"].items():
            m = v["mobile_median"]
            print(f"lighthouse {k}: mobile perf {m['performance']} a11y {m['accessibility']} bp {m['best_practices']} seo {m['seo']}")
        prev = data.get("previous")
        note = None
        if prev:
            note = lighthouse.comparability(summ["benchmark_index_median"],
                                            lighthouse.previous_index((audit_dir / prev / "evidence").resolve()))
        summ["comparability_note"] = note
        (ev / "lighthouse" / "summary.json").write_text(json.dumps(summ, indent=1))
        if note:
            print("\nWARNING: " + note.replace("<b>", "").replace("</b>", "")
                  + "\nCopy the note into areas.perf.warning in audit.yaml if the speed section cites lab numbers.")
