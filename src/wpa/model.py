"""The audit data model: one `audit.yaml` per audit, one profile per vertical.

An audit compares a *subject* site against a *benchmark*. Everything a report shows comes
from `audit.yaml`; measurements are stored once per area with a value for each site, so
the subject's report and the benchmark's report can never disagree. The format is
documented in README.md ("audit.yaml").
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from wpa import config

SCHEMA = 1
STATUSES = {"ok", "gap", "unc"}            # checklist rows
ACTION_STATUSES = {"open", "part", "done"}  # action-plan items


class AuditError(ValueError):
    """audit.yaml or a profile is malformed. The message says where."""


@dataclass
class Profile:
    name: str
    categories: list[dict]          # [{key, label, weight}], weights sum to 100
    bands: list[dict]               # [{min, label}], highest first
    method: str = ""                # HTML, appended to every report
    footer: str = ""
    checklist: list[dict] = field(default_factory=list)  # canonical compliance rows
    raw: dict = field(default_factory=dict)

    @classmethod
    def load(cls, name: str, profiles_dir: Path | None = None) -> "Profile":
        """`profiles_dir` pins one folder; by default the user's folder is searched, then the bundled profiles."""
        path = profiles_dir / name / "profile.yaml" if profiles_dir else config.profile_path(name)
        if path is None or not path.exists():
            have = ", ".join(config.available_profiles()) or "none"
            raise AuditError(f"unknown profile {name!r}. Available: {have}. "
                             f"Your own profiles go in {config.user_profiles_dir()}/<name>/profile.yaml")
        raw = yaml.safe_load(path.read_text())
        cats = raw.get("categories") or []
        if sum(c["weight"] for c in cats) != 100:
            raise AuditError(f"profile {name}: category weights sum to {sum(c['weight'] for c in cats)}, not 100")
        bands = sorted(raw.get("bands") or [], key=lambda b: -b["min"])
        return cls(name=name, categories=cats, bands=bands, method=raw.get("method", ""),
                   footer=raw.get("footer", ""), checklist=raw.get("checklist", []), raw=raw)

    def band(self, score: int) -> str:
        for b in self.bands:
            if score >= b["min"]:
                return b["label"]
        return self.bands[-1]["label"] if self.bands else ""

    @property
    def keys(self) -> list[str]:
        return [c["key"] for c in self.categories]


@dataclass
class Audit:
    dir: Path
    data: dict
    profile: Profile
    previous: "Audit | None" = None

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, audit_dir: Path | str, *, with_previous: bool = True, profiles_dir: Path | None = None) -> "Audit":
        audit_dir = Path(audit_dir).expanduser().resolve()
        path = audit_dir / "audit.yaml"
        if not path.exists():
            raise AuditError(f"no audit.yaml in {audit_dir}")
        data = yaml.safe_load(path.read_text()) or {}
        profile = Profile.load(data.get("profile", ""), profiles_dir)
        audit = cls(dir=audit_dir, data=data, profile=profile)
        errors = audit.validate()
        if errors:
            raise AuditError(f"{path}:\n  " + "\n  ".join(errors))
        prev = data.get("previous")
        if with_previous and prev:
            audit.previous = cls.load(audit_dir / prev, with_previous=False, profiles_dir=profiles_dir)
        return audit

    def validate(self) -> list[str]:
        d, errs = self.data, []
        if d.get("schema") != SCHEMA:
            errs.append(f"schema must be {SCHEMA}")
        sites = d.get("sites") or {}
        if len(sites) != 2:
            errs.append("sites: exactly two sites (the subject and the benchmark)")
        if d.get("subject") not in sites:
            errs.append("subject: must name one of the sites")
        areas = d.get("areas") or {}
        for key in self.profile.keys:
            a = areas.get(key)
            if a is None:
                errs.append(f"areas.{key}: missing (the profile requires it)")
                continue
            for s in sites:
                sc = (a.get("scores") or {}).get(s)
                if sc is None:
                    errs.append(f"areas.{key}.scores.{s}: missing")
                    continue
                if not isinstance(sc.get("score"), int) or not 0 <= sc["score"] <= 100:
                    errs.append(f"areas.{key}.scores.{s}.score: an integer 0-100")
                if sc.get("measured", True) == "carried" and not sc.get("reason"):
                    errs.append(f"areas.{key}.scores.{s}: carried scores need a reason")
            for i, row in enumerate(a.get("rows") or []):
                if "label" not in row:
                    errs.append(f"areas.{key}.rows[{i}]: needs a label")
                if a.get("checklist"):
                    for s in sites:
                        v = row.get(s)
                        if v is not None and (v.get("status") if isinstance(v, dict) else None) not in STATUSES:
                            errs.append(f"areas.{key}.rows[{i}].{s}.status: one of {sorted(STATUSES)}")
        for s, rep in (d.get("report") or {}).items():
            if s not in sites:
                errs.append(f"report.{s}: not a site")
            for g in (rep.get("actions") or {}).get("groups", []):
                for it in g.get("items", []):
                    st = it.get("status")
                    if st is not None and st not in ACTION_STATUSES:
                        errs.append(f"report.{s} action {it.get('id')}: status one of {sorted(ACTION_STATUSES)}")
        return errs

    # ------------------------------------------------------------------ facts
    @property
    def subject(self) -> str:
        return self.data["subject"]

    @property
    def sites(self) -> dict:
        return self.data["sites"]

    def other(self, site: str) -> str:
        return next(s for s in self.sites if s != site)

    @property
    def benchmark(self) -> str:
        return self.other(self.subject)

    @property
    def date(self) -> dt.date:
        d = self.data["date"]
        return d if isinstance(d, dt.date) else dt.date.fromisoformat(str(d))

    @property
    def label(self) -> str:
        """How this audit is named next to another one: its label, else its date."""
        return self.data.get("label") or f"{self.date.day} {self.date:%B %Y}"

    def area(self, key: str) -> dict:
        return self.data["areas"][key]

    def score(self, key: str, site: str) -> dict:
        return self.area(key)["scores"][site]

    def total(self, site: str) -> int:
        return round(sum(self.score(c["key"], site)["score"] * c["weight"] for c in self.profile.categories) / 100)

    def band(self, site: str) -> str:
        return self.profile.band(self.total(site))

    def changes(self, site: str) -> list[dict]:
        """Per-area previous vs current score for `site`, for the 'What changed' table."""
        if not self.previous:
            return []
        out = []
        for c in self.profile.categories:
            cur = self.score(c["key"], site)
            try:
                prev = self.previous.score(c["key"], site)["score"]
            except KeyError:
                prev = None
            carried = cur.get("measured", True) == "carried"
            out.append(dict(key=c["key"], label=c["label"], previous=prev, current=cur["score"],
                            carried=carried, change=cur.get("change") or (f"Not re-measured: {cur['reason']}" if carried else "")))
        return out

    def previous_row(self, key: str, label: str, site: str):
        """The same row's value for `site` in the previous audit, matched by label.

        A row renamed since the previous audit says so with `was: <old label>`."""
        for r in self.area(key).get("rows") or []:
            if r.get("label") == label and r.get("was"):
                label = r["was"]
        if not self.previous:
            return None
        try:
            rows = self.previous.area(key).get("rows") or []
        except KeyError:
            return None
        for r in rows:
            if r.get("label") == label:
                return r.get(site)
        return None
