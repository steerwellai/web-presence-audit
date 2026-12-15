"""audit.yaml -> report HTML, one report per site.

Every number and row comes from the audit; nothing a report shows is a literal in code.
"""
from __future__ import annotations

import math

from jinja2 import Environment, FileSystemLoader, select_autoescape

from wpa.config import TEMPLATES_DIR
from wpa.render.pdf import css
from wpa.model import Audit

PILL = {
    "ok": '<span class="pill ok">OK</span>', "gap": '<span class="pill gap">Gap</span>',
    "unc": '<span class="pill unc">Unclear</span>',
    "done": '<span class="pill ok">Done</span>', "part": '<span class="pill unc">Part</span>',
    "open": '<span class="pill gap">Open</span>',
}


def ring(score: int, band: str) -> str:
    r = 62
    c = 2 * math.pi * r
    return f"""<svg class="ring" width="170" height="170" viewBox="0 0 170 170" role="img" aria-label="Overall score {score} of 100">
<circle cx="85" cy="85" r="{r}" fill="none" stroke="#ecebe6" stroke-width="12"/>
<circle cx="85" cy="85" r="{r}" fill="none" stroke="#2a78d6" stroke-width="12" stroke-linecap="round"
 stroke-dasharray="{c * score / 100:.1f} {c:.1f}" transform="rotate(-90 85 85)"/>
<text x="85" y="86" text-anchor="middle" font-size="44" font-weight="600" fill="#1b1b1a">{score}</text>
<text x="85" y="108" text-anchor="middle" font-size="11" fill="#7a7974" font-family="Inter, DejaVu Sans">out of 100</text>
<text x="85" y="126" text-anchor="middle" font-size="11" fill="#1b1b1a" font-weight="600" font-family="Inter, DejaVu Sans">{band}</text>
</svg>"""


def table(head: list[str], rows: list[list[str]]) -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{'' if x is None else x}</td>" for x in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


def ul(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


class Report:
    """One site's report. `me` is the site the report is about; `other` is the comparison."""

    def __init__(self, audit: Audit, me: str):
        self.a, self.me, self.other = audit, me, audit.other(me)
        self.prof = audit.profile
        self.rep = (audit.data.get("report") or {}).get(me, {})

    def name(self, s: str) -> str:
        return self.a.sites[s]["name"]

    def short(self, s: str) -> str:
        return self.a.sites[s].get("short") or self.name(s)

    # ------------------------------------------------------------------ blocks
    def bars(self) -> str:
        rows = []
        for c in self.prof.categories:
            a, b = self.a.score(c["key"], self.me)["score"], self.a.score(c["key"], self.other)["score"]
            rows.append(
                f'<div class="lab">{c["label"]}<small>weight {c["weight"]}%</small></div>'
                f'<div class="track"><div class="bar" style="width:{a * 0.88}%;background:var(--blue)"><span>{a}</span></div>'
                f'<div class="bar" style="width:{b * 0.88}%;background:var(--orange)"><span>{b}</span></div></div>')
        role = "benchmark" if self.other == self.a.benchmark else "comparison"
        return (f'<div class="legend"><span><i class="sw" style="background:var(--blue)"></i>{self.name(self.me)}</span>'
                f'<span><i class="sw" style="background:var(--orange)"></i>{self.name(self.other)} ({role})</span></div>'
                f'<div class="bars">{"".join(rows)}</div><p class="note" style="margin-top:6pt">Each area scored 0&ndash;100; '
                f'see the scorecard for the reasoning behind every number.</p>')

    def scorecard(self) -> str:
        rows = ""
        for c in self.prof.categories:
            sc = self.a.score(c["key"], self.me)
            why = sc.get("rationale", "")
            if sc.get("measured", True) == "carried":
                why = f'<i>Carried forward from {self.a.previous.label if self.a.previous else "the previous audit"}: {sc["reason"]}</i> ' + why
            rows += (f'<tr><td><b>{c["label"]}</b></td><td class="num">{c["weight"]}%</td><td class="num"><b>{sc["score"]}</b></td>'
                     f'<td class="num">{self.a.score(c["key"], self.other)["score"]}</td><td>{why}</td></tr>')
        bands = " &middot; ".join(
            f'{b["min"]}+ {b["label"]}' if i == 0 else
            (f'{b["min"]}&ndash;{self.prof.bands[i - 1]["min"] - 1} {b["label"]}' if b["min"] > 0 else f'under {self.prof.bands[i - 1]["min"]} {b["label"]}')
            for i, b in enumerate(self.prof.bands))
        me, ot = self.me, self.other
        return (f'<table><thead><tr><th>Area</th><th class="num">Weight</th><th class="num">{self.name(me)}</th>'
                f'<th class="num">{self.name(ot)}</th><th>Why this score ({self.name(me)})</th></tr></thead><tbody>{rows}'
                f'<tr><td><b>Overall (weighted)</b></td><td class="num">100%</td><td class="num"><b>{self.a.total(me)}</b></td>'
                f'<td class="num">{self.a.total(ot)}</td><td>{self.a.band(me)}. Bands: {bands}.</td></tr></tbody></table>')

    def changes(self) -> str:
        ch = self.a.changes(self.me)
        if not ch:
            return ""
        prev, cur = self.a.previous.label, self.a.label
        rows = [[c["label"], "" if c["previous"] is None else str(c["previous"]),
                 str(c["current"]) if c["carried"] or c["previous"] == c["current"] else f'<b>{c["current"]}</b>',
                 c["change"]] for c in ch]
        pt = self.a.previous.total(self.me)
        rows.append(["<b>Overall</b>", f"<b>{pt}</b>", f"<b>{self.a.total(self.me)}</b>",
                     f'{self.a.previous.band(self.me)} &rarr; {self.a.band(self.me)}' if pt != self.a.total(self.me) else self.a.band(self.me)])
        return f'<div class="keep"><h2>What changed since {prev}</h2>{table(["Area", prev.capitalize(), cur.capitalize(), "What changed"], rows)}</div>'

    def section(self, n: int, cat: dict) -> str:
        key, a = cat["key"], self.a.area(cat["key"])
        me, ot = self.me, self.other
        title = a.get("title") or cat["label"]
        out = [f'<h2{" class=\"pb\"" if a.get("page_break", {}).get(me) else ""}>{n}. {title}</h2>']
        sc = a["scores"][me]
        if sc.get("measured", True) == "carried":
            src = self.a.previous.label if self.a.previous else "the previous audit"
            out.append(f'<p class="note">Not re-measured this time: {sc["reason"]} Figures are from {src}.</p>')
        rows = a.get("rows") or []
        compare = a.get("compare_previous") and self.a.previous and me == self.a.subject and sc.get("measured", True) != "carried"
        label_col = (a.get("columns") or ["Measure"])[0]
        if a.get("checklist"):
            def cell(v): return PILL[v["status"]] if isinstance(v, dict) else ""
            def note(v): return v.get("note", "") if isinstance(v, dict) else ""
            if compare:
                head = [label_col, self.a.previous.label.capitalize(), self.a.label.capitalize(), self.short(ot), f"Notes ({self.short(me)})"]
                body = [[r["label"], cell(self.a.previous_row(key, r["label"], me) or {}), cell(r.get(me)), cell(r.get(ot)), note(r.get(me))] for r in rows]
            else:
                head = [label_col, self.short(me), self.short(ot), f"Notes ({self.short(me)})"]
                body = [[r["label"], cell(r.get(me)), cell(r.get(ot)), note(r.get(me))] for r in rows]
        else:
            if compare:
                head = [label_col, f"{self.short(me)}, {self.a.previous.label}", f"{self.short(me)}, {self.a.label}", f"{self.short(ot)}"]
                body = [[r["label"], self.a.previous_row(key, r["label"], me) or "&mdash;", r.get(me, ""), r.get(ot, "")] for r in rows]
            else:
                role = "benchmark" if ot == self.a.benchmark else "comparison"
                head = [label_col, self.name(me), f"{self.short(ot)} ({role})"]
                body = [[r["label"], r.get(me, ""), r.get(ot, "")] for r in rows]
        if rows:
            out.append(table(head, body))
        if a.get("warning"):
            out.append(f'<p class="note"><b>Comparability:</b> {a["warning"]}</p>')
        out += [p if p.lstrip().startswith("<") else f"<p>{p}</p>" for p in (a.get("notes") or {}).get(me, [])]
        return "\n".join(out)

    def actions(self) -> str:
        act = self.rep.get("actions")
        if not act:
            return ""
        groups = act.get("groups", [])
        has_status = any("status" in it for g in groups for it in g.get("items", []))
        cols = act.get("columns") or ["Owner", "Effort"]
        out = [f'<h2 class="pb">{act.get("title", "Action plan")}</h2>']
        for g in groups:
            if g.get("title"):
                out.append(f'<h3>{g["title"]}</h3>')
            head = ["#", "Action"] + cols + (["Status"] if has_status else [])
            body = []
            for it in g.get("items", []):
                row = [f'<span class="pri">{it["id"]}</span>', it["text"]] + [it.get(c.lower(), "") for c in cols]
                if has_status:
                    st = it.get("status")
                    row.append((PILL[st] + (" " + it["status_note"] if it.get("status_note") else "")) if st else "")
                body.append(row)
            out.append(table(head, body))
        return "\n".join(out)

    # ------------------------------------------------------------------ page
    def html(self) -> str:
        env = Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=select_autoescape(disabled_extensions=("j2",), default=False))
        s = self.a.sites
        sections = "\n".join(self.section(i, c) for i, c in enumerate(self.prof.categories, 1))
        method_notes = self.a.data.get("method_notes") or []
        return env.get_template("report.html.j2").render(
            name=self.name(self.me), site=s[self.me], other=s[self.other],
            other_role="Benchmarked against" if self.other == self.a.benchmark else "Compared with",
            eyebrow_date=f"{self.a.date.day} {self.a.date:%B %Y}" + (f" &middot; {self.a.data['label']}" if self.a.data.get("label") else ""),
            full_date=f"{self.a.date.day} {self.a.date:%B %Y}" + (f" ({self.a.data['label']})" if self.a.data.get("label") else ""),
            ring=ring(self.a.total(self.me), self.a.band(self.me)),
            verdict=self.rep.get("verdict", ""), changes=self.changes(),
            strengths=ul(self.rep.get("strengths", [])), gaps=ul(self.rep.get("gaps", [])),
            gaps_title=self.rep.get("gaps_title", "Biggest gaps"),
            bars=self.bars(), scorecard=self.scorecard(), sections=sections, actions=self.actions(),
            closing="\n".join(p if p.lstrip().startswith("<") else f"<p>{p}</p>" for p in self.rep.get("closing", [])),
            method=self.prof.method, method_notes="\n".join(f"<p>{p}</p>" for p in method_notes),
            footer=self.prof.footer, css=css(),
        )
