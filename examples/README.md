# Sample audit

`northwind-aesthetics/` is what an audit folder looks like after the skill has run: one `audit.yaml`
per audit and the PDFs rendered from it. The evidence and findings folders a real audit also holds
are left out.

**Both businesses are invented.** Northwind Aesthetics, Brightwater Medspa and Marlow Bay do not
exist, the domains are reserved `.example` names, and every number was written by hand to show what
a report looks like. No real business was audited.

| Folder | What it is | Reports |
|---|---|---|
| `2026-03-02/` | The first audit: Northwind scores 51 against Brightwater's 72 | [Northwind](northwind-aesthetics/2026-03-02/Northwind-Aesthetics-Web-Presence-Audit-2026-03-02.pdf) · [Brightwater](northwind-aesthetics/2026-03-02/Brightwater-Medspa-Web-Presence-Audit-2026-03-02.pdf) |
| `2026-04-13/` | The re-audit six weeks later: 68, with a "What changed" table and before/after columns | [Northwind](northwind-aesthetics/2026-04-13/Northwind-Aesthetics-Web-Presence-Audit-2026-04-13.pdf) · [Brightwater](northwind-aesthetics/2026-04-13/Brightwater-Medspa-Web-Presence-Audit-2026-04-13.pdf) |

Render them yourself from a checkout:

```bash
wpa render examples/northwind-aesthetics/2026-04-13 --all
WPA_AUDITS_DIR=examples wpa status northwind-aesthetics
```

The re-audit's `audit.yaml` is the best reference for the format: it uses `previous:`, carried
scores, `compare_previous`, a renamed row (`was:`) and action statuses.
