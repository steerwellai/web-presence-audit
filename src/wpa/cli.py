"""wpa: web-presence audits.

    wpa new <subject-url> --benchmark <url> --profile medspa-fl [--slug x]
    wpa collect <audit-dir>            # crawl, Lighthouse, security checks -> evidence/
    wpa render  <audit-dir> [--all]    # audit.yaml -> HTML + PDF (subject; --all adds the benchmark)
    wpa reaudit <subject-slug>         # new dated audit seeded from the latest one, then collect
    wpa status  <subject-slug>         # score history
    wpa check   <audit-dir>            # validate audit.yaml
    wpa paths                          # where the audits, the rubric and each profile are
    wpa doctor                         # are Chrome, Node, dig, openssl and curl installed?
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

from wpa import config
from wpa.config import audits_dir
from wpa.model import Audit, AuditError, Profile


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def domain(url: str) -> str:
    return re.sub(r"^https?://", "", url).split("/")[0].removeprefix("www.")


def audit_dirs(slug: str) -> list[Path]:
    base = audits_dir() / slug
    return sorted([p for p in base.iterdir() if (p / "audit.yaml").exists()], key=lambda p: p.name) if base.exists() else []


def new_dir(slug: str) -> Path:
    base = audits_dir() / slug
    stem = dt.date.today().isoformat()
    for suffix in [""] + [f"-{c}" for c in "bcdefghij"]:
        if not (base / (stem + suffix)).exists():
            return base / (stem + suffix)
    raise SystemExit("too many audits today")


def pdf_name(audit: Audit, site: str) -> str:
    return f'{slugify(audit.sites[site]["name"]).title().replace("-", "-")}-Web-Presence-Audit-{audit.date.isoformat()}'


# ------------------------------------------------------------------ commands
def cmd_new(args) -> Path:
    prof = Profile.load(args.profile)
    subj, bench = domain(args.subject), domain(args.benchmark)
    skey, bkey = slugify(subj.split(".")[0]), slugify(bench.split(".")[0])
    d = new_dir(args.slug or skey)
    (d / "evidence").mkdir(parents=True)
    (d / "findings").mkdir()
    todo = "TODO"
    data = {
        "schema": 1, "profile": prof.name, "date": dt.date.today().isoformat(), "subject": skey,
        "sites": {skey: {"name": todo, "short": todo, "domain": subj, "url": args.subject, "city": todo, "clinician": ""},
                  bkey: {"name": todo, "short": todo, "domain": bench, "url": args.benchmark, "city": todo, "clinician": ""}},
        "areas": {c["key"]: {"scores": {skey: {"score": 0, "rationale": todo}, bkey: {"score": 0, "rationale": todo}}, "rows": []}
                  for c in prof.categories},
        "report": {skey: {"verdict": todo, "strengths": [], "gaps": [], "actions": {"groups": []}},
                   bkey: {"verdict": todo, "strengths": [], "gaps": [], "actions": {"groups": []}}},
    }
    data["areas"]["comp"] = dict(data["areas"].get("comp", {}), checklist=True,
                                 rows=[{"label": r["label"]} for r in prof.checklist]) if "comp" in data["areas"] else None
    data["areas"] = {k: v for k, v in data["areas"].items() if v is not None}
    (d / "audit.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120))
    print(d)
    return d


def cmd_render(args) -> None:
    from wpa.render.pdf import print_pdf
    from wpa.render.report import Report
    audit = Audit.load(args.dir)
    sites = [audit.subject] + ([audit.benchmark] if args.all else [])
    for s in sites:
        stem = pdf_name(audit, s)
        html = audit.dir / f"{stem}.html"
        html.write_text(Report(audit, s).html())
        if not args.html_only:
            print_pdf(html, audit.dir / f"{stem}.pdf")
        print(f"{audit.sites[s]['name']}: {audit.total(s)} ({audit.band(s)})  {audit.dir / (stem + ('.html' if args.html_only else '.pdf'))}")


def cmd_check(args) -> None:
    a = Audit.load(args.dir)
    print(f"ok: {a.dir}  " + "  ".join(f"{a.sites[s]['name']} {a.total(s)}" for s in a.sites))


def cmd_status(args) -> None:
    dirs = audit_dirs(args.slug)
    if not dirs:
        raise SystemExit(f"no audits under {audits_dir() / args.slug}")
    first = Audit.load(dirs[0], with_previous=False)
    keys = first.profile.keys
    print(f"{'audit':<16}{'label':<20}" + "".join(f"{k:>7}" for k in keys) + f"{'total':>7}  band")
    for d in dirs:
        a = Audit.load(d, with_previous=False)
        s = a.subject
        print(f"{d.name:<16}{(a.data.get('label') or ''):<20}" + "".join(f"{a.score(k, s)['score']:>7}" for k in keys)
              + f"{a.total(s):>7}  {a.band(s)}")


def cmd_reaudit(args) -> Path:
    dirs = audit_dirs(args.slug)
    if not dirs:
        raise SystemExit(f"no previous audit under {audits_dir() / args.slug}; use `wpa new`")
    prev = dirs[-1]
    data = yaml.safe_load((prev / "audit.yaml").read_text())
    d = new_dir(args.slug)
    (d / "evidence").mkdir(parents=True)
    (d / "findings").mkdir()
    data["date"] = dt.date.today().isoformat()
    data["previous"] = f"../{prev.name}"
    data["label"] = args.label or "re-audit"
    for area in data["areas"].values():
        for sc in area["scores"].values():
            # Nothing counts as measured until the skill re-measures it or marks it carried.
            sc["measured"] = "pending"
            sc.pop("change", None)
    (d / "audit.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120))
    print(f"{d}  (previous: {prev.name})")
    if not args.no_collect:
        from wpa.collect.run import collect
        collect(d)
    return d


def cmd_collect(args) -> None:
    from wpa.collect.run import collect
    collect(Path(args.dir).expanduser().resolve(), only=args.only, runs=args.runs, max_pages=args.max_pages)


def cmd_paths(args) -> None:
    """One `label<TAB>path` per line, for the skill's reviewers and for anyone adding a profile."""
    lines = [("audits", audits_dir()), ("rubric", config.RUBRIC), ("user profiles", config.user_profiles_dir())]
    lines += [(f"profile {name}", path) for name, path in config.available_profiles().items()]
    for label, path in lines:
        print(f"{label}\t{path}")


def cmd_doctor(args) -> None:
    """Say which of the outside tools are installed and what each one is for. Exit 1 if any is missing."""
    from wpa.render.pdf import find_chrome
    tools = [("chrome", find_chrome(), "prints the PDF and runs Lighthouse (Chrome or Chromium; or set WPA_CHROME)"),
             ("npx", shutil.which("npx"), "runs Lighthouse (comes with Node.js)"),
             ("dig", shutil.which("dig"), "DNS, email-authentication and DNSSEC checks"),
             ("openssl", shutil.which("openssl"), "TLS version checks"),
             ("curl", shutil.which("curl"), "response headers and domain registration records")]
    for name, found, purpose in tools:
        print(f"{'ok' if found else 'MISSING':<9}{name:<9}{purpose}")
    if not all(found for _, found, _ in tools):
        sys.exit(1)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="wpa", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new"); n.add_argument("subject"); n.add_argument("--benchmark", required=True)
    n.add_argument("--profile", default="medspa-fl"); n.add_argument("--slug"); n.set_defaults(f=cmd_new)
    c = sub.add_parser("collect"); c.add_argument("dir"); c.add_argument("--only", choices=["crawl", "lighthouse", "security"], action="append")
    c.add_argument("--runs", type=int, default=3)
    c.add_argument("--max-pages", type=int, default=500, help="most sitemap URLs to fetch per site (default 500)")
    c.set_defaults(f=cmd_collect)
    r = sub.add_parser("render"); r.add_argument("dir"); r.add_argument("--all", action="store_true")
    r.add_argument("--html-only", action="store_true"); r.set_defaults(f=cmd_render)
    ra = sub.add_parser("reaudit"); ra.add_argument("slug"); ra.add_argument("--label"); ra.add_argument("--no-collect", action="store_true")
    ra.set_defaults(f=cmd_reaudit)
    s = sub.add_parser("status"); s.add_argument("slug"); s.set_defaults(f=cmd_status)
    k = sub.add_parser("check"); k.add_argument("dir"); k.set_defaults(f=cmd_check)
    sub.add_parser("paths").set_defaults(f=cmd_paths)
    sub.add_parser("doctor").set_defaults(f=cmd_doctor)
    args = p.parse_args(argv)
    try:
        args.f(args)
    except (AuditError, RuntimeError, FileNotFoundError) as e:
        sys.exit(f"wpa: {e}")
    except subprocess.CalledProcessError as e:
        why = "\n".join((e.stderr or "").strip().splitlines()[-8:])
        sys.exit(f"wpa: {Path(str(e.cmd[0])).name} failed (exit {e.returncode})" + (f":\n{why}" if why else ""))
    except subprocess.TimeoutExpired as e:
        sys.exit(f"wpa: {Path(str(e.cmd[0])).name} did not finish in {e.timeout:.0f} s")


if __name__ == "__main__":
    main()
