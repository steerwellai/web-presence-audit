# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Claude Code plugin for web-presence audits of local businesses: a subject site against one
benchmark competitor, scored against a written rubric with a per-vertical profile, and rendered to
PDF. The mechanical parts are the `wpa` CLI (`src/wpa/`); the judgment parts are the `audit` skill
(`skills/audit/`), which runs four reviewers in parallel. **To run an audit, follow
`skills/audit/SKILL.md`.** `README.md` has the commands and the `audit.yaml` format.

It is local-only: nothing is hosted and nothing is deployed.

## Where things live

- `.claude-plugin/`: the plugin manifest and a one-plugin marketplace manifest. The repo root is the
  plugin, so `claude plugin marketplace add steerwellai/web-presence-audit` installs from here.
- `skills/audit/`: `SKILL.md` and the four reviewer prompts in `reviewers/`. The skill runs the CLI
  with `uvx --from "${CLAUDE_PLUGIN_ROOT}" wpa`, so the code it runs is always the plugin's own copy
  and nothing is written into the plugin folder.
- `src/wpa/model.py`: `audit.yaml` loading, validation, totals and bands, the diff against the
  previous audit, and renamed-row matching (`was:`).
- `src/wpa/render/`: the report HTML (a Jinja page plus Python helpers), CSS with fonts vendored and
  embedded, and the headless-Chrome print.
- `src/wpa/collect/`: the sitemap crawl, Lighthouse, passive security checks, and the comparability
  guard.
- `src/wpa/profiles/<name>/profile.yaml` (one bundled profile, `medspa-fl`) and `src/wpa/rubric.md`:
  shipped inside the package so they exist however `wpa` is installed. A user's own profiles live in `$WPA_PROFILES_DIR` (default
  `<audits>/_profiles/`) and are found first (`config.profile_path`).
- `examples/northwind-aesthetics/`: a sample audit and re-audit of two **invented** businesses, with
  the rendered PDFs. `docs/` holds the page images the README shows.
- **Audit data is outside the repo**, in `$WPA_AUDITS_DIR` (default
  `~/Documents/web-presence-audits/<subject>/<date>/`). It holds a client's details and a
  competitor's, often a named person. `.gitignore` excludes `audits/` and `*.pdf` (except under
  `examples/`) so nothing lands here by accident.

## Design decisions (settled; reasons recorded)

- **Measurements are stored once, as shared rows with a value per site.** A benchmark report that
  quotes the subject's numbers goes stale the moment the subject is re-scored. Both reports read
  the same rows, so they cannot disagree.
- **Previous values are looked up, never retyped.** The "What changed" table and the before/after
  columns come from `previous:`. A renamed row carries `was:`.
- **Lighthouse lab numbers are only compared within a session.**
  - An early re-audit on a machine running about 2× slower made an unchanged benchmark fall from
    88 to 65.
  - So `collect` alternates the two sites within each run, records `benchmarkIndex`, and warns when
    it differs by more than 25% from the previous audit.
  - The rubric says not to move the speed score on lab performance alone.
- **Passive only.** The security collector does DNS lookups, one TLS handshake per protocol version,
  and a normal request per host. Don't add scanners. The crawl stops at 500 sitemap URLs per site
  unless `--max-pages` says otherwise.
- **"Could not test" is not "passed".** A check this machine cannot make is recorded as unknown
  (`null`) and left ungraded. OpenSSL 3 will not offer TLS 1.0/1.1 by default, and reporting that as
  "the site refuses them" grades a weak site A.
- **Evidence is kept, never deleted.** Re-audits compare against it.
- **The `audit.yaml` schema is stable** (`schema: 1`). People keep audits for years and re-audit
  against them; a change that stops an old file loading needs a migration, not a rename.
- **A new vertical is a profile, never a code change.** If a profile cannot express something, extend
  the profile format for everyone.

## Commands

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q                       # no network, no Chrome
.venv/bin/wpa doctor                                # are Chrome, Node, dig, openssl, curl installed?
.venv/bin/wpa render examples/northwind-aesthetics/2026-04-13 --all [--html-only]
claude plugin validate .                            # the manifests and the skill
claude --plugin-dir .                               # try the skill from this checkout
```

To check a PDF visually, run `pdftoppm -r 55 -png <pdf> pg` and view page 1, the scorecard and the
action plan. Headless Chrome needs `--virtual-time-budget` for fonts to settle; `render/pdf.py`
passes it. After changing a profile, the template or the CSS, re-render the example and commit the
new PDFs and the images in `docs/` with it.

`uvx --from <this folder>` caches its build; while developing, use `.venv/bin/wpa`.

## Rules that apply to every change

- No real audit's subject, competitor, place or person in the repo: not in examples, tests,
  profiles, comments or commit messages. That includes a list of names to avoid: a blocklist in the
  tree publishes exactly what it blocks. A profile written for one client is that client's too;
  keep it in your own profile folder unless it is general enough that nobody could tell.
- The version is in two places, `pyproject.toml` and `.claude-plugin/plugin.json`. Bump both
  together: installed copies only update when the plugin's version changes.
- The licence is PolyForm Shield 1.0.0 (`LICENSE`, `NOTICE`): source-available, not open source.
  Anyone may use it, but not to provide audits to others or to compete with Steerwell AI. Never
  describe the repo as open source or MIT, and keep the `Required Notice` and `Licensor Line of
  Business` lines.
- The compliance section is a risk screen, not legal advice. Every profile's method text and footer
  say so; a new profile must too.
