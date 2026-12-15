# web-presence-audit

<p align="center">
  <a href="examples/northwind-aesthetics/2026-04-13/Northwind-Aesthetics-Web-Presence-Audit-2026-04-13.pdf"><img src="docs/sample-page-1.png" alt="First page of a sample re-audit report: an overall score of 68, a table of what changed since the first audit, strengths and remaining gaps" width="620"></a>
</p>

A Claude Code plugin that audits a local business's web presence against one competitor and hands
you a finished PDF report. It measures both sites the same way, scores them against a written rubric,
and when you re-audit later the report shows what changed.

Six areas: on-site SEO, local search and reviews, social media, speed and accessibility, DNS/email/web
security, and regulatory compliance. Everything runs on your machine; nothing is hosted.

**Licence:** source-available, not open source. You may use it freely, including on your own
business. You may not use it to provide audits to others or to compete with Steerwell AI. See
[Licence](#licence).

The report above is a sample. Both businesses in it are invented.
[Read the full PDF](examples/northwind-aesthetics/2026-04-13/Northwind-Aesthetics-Web-Presence-Audit-2026-04-13.pdf),
or [the benchmark's copy](examples/northwind-aesthetics/2026-04-13/Brightwater-Medspa-Web-Presence-Audit-2026-04-13.pdf)
of the same audit.

## Install

In Claude Code:

```
/plugin marketplace add steerwellai/web-presence-audit
/plugin install web-presence-audit@web-presence-audit
```

On Claude Code 2.1.275 or later, one line does both:

```
/plugin install web-presence-audit --marketplace steerwellai/web-presence-audit
```

It runs on macOS and Linux, and needs [`uv`](https://docs.astral.sh/uv/), Google Chrome or Chromium,
Node.js 18.20 or later, and `dig`, `openssl` and `curl`. The plugin checks for them before it starts
and tells you what is missing.

## Use

Ask for it in plain words, from any folder:

> Audit https://www.your-business.com against https://www.a-competitor.com

> Re-audit your-business

A full audit crawls the pages in both sitemaps (up to 500 per site), runs Lighthouse three times per
site, checks DNS, email authentication, TLS and headers, then has four reviewers read the evidence
in parallel. The measuring takes about ten minutes for two small sites; the reviews take longer and
use a real amount of Claude usage, because they read every page that was fetched.

You can also drive the CLI yourself:

```bash
alias wpa='uvx --from git+https://github.com/steerwellai/web-presence-audit wpa'

wpa doctor                                                            # are the outside tools installed?
wpa new https://www.subject.com/ --benchmark https://www.competitor.com/ --profile medspa-fl
wpa collect ~/Documents/web-presence-audits/subject/2026-10-01         # crawl, Lighthouse, security
#   ... write audit.yaml (this is the part the skill does) ...
wpa check   ~/Documents/web-presence-audits/subject/2026-10-01
wpa render  ~/Documents/web-presence-audits/subject/2026-10-01 --all   # both PDFs
wpa reaudit subject                                                    # later: a new folder seeded from the last one
wpa status  subject                                                    # score history
```

## What you get

Audit data lives in `$WPA_AUDITS_DIR` (default `~/Documents/web-presence-audits`), one folder per
subject and one per audit inside it:

```
<subject>/<YYYY-MM-DD>/
  audit.yaml                                  the only input to the PDF
  evidence/crawl/  lighthouse/  security/     what was measured, kept for the next re-audit
  findings/seo-onsite.md  offsite.md  dns-security.md  compliance.md
  <Subject>-Web-Presence-Audit-<date>.pdf     and the benchmark's own copy
```

Two reports come out of one audit: the subject's, with an action plan, and the benchmark's. Both read
the same rows, so they cannot disagree.

<p align="center">
  <img src="docs/sample-scorecard.png" alt="Scorecard page: each area's weight, both scores and the reasoning behind the subject's score" width="400">
  <img src="docs/sample-compliance.png" alt="Compliance checklist: each rule marked OK, Gap or Unclear for the first audit, the re-audit and the benchmark" width="400">
</p>

[`examples/`](examples/) holds the sample's first audit and its re-audit, with their `audit.yaml`
files.

## How scoring works

- **The rubric** ([`src/wpa/rubric.md`](src/wpa/rubric.md)) says what 25, 50, 75 and 95 look like in
  each area. Every score needs evidence gathered in that audit, and a rationale naming the two or
  three facts that set the number.
- **The profile** sets the weights. Each area is scored 0 to 100, and the total is
  `round(Σ score × weight / 100)`. The profile's bands turn it into a word (for `medspa-fl`: 85
  Strong, 70 Competitive, 55 Developing, otherwise Needs work).
- **Subject and benchmark are measured in the same session**, by the same standard.
- **A re-audit changes only what changed.** An area nobody worked on is carried forward with a
  reason, and the report says so.
- **Lighthouse lab numbers are only compared within a session.** They depend on the machine: a
  laptop running half as fast once made an unchanged site fall from 88 to 65. So the two sites are run
  alternately, the machine's speed is recorded, and `wpa collect` warns when it differs by more than
  25% from the previous audit.

Scores are an analyst's judgment against a stated rubric. They are for comparison and for tracking
one business over time, not an absolute standard.

## Profiles

A profile holds everything that depends on the kind of business and where it operates, so the code
and the rubric stay the same for every audit. One ships with the plugin:

| Profile | For |
|---|---|
| [`medspa-fl`](src/wpa/profiles/medspa-fl/profile.yaml) | A medical spa or injector practice in Florida, one location, local clientele |

Auditing anything else means writing a profile first. That is deliberate: a compliance checklist
written for one trade in one state is wrong for another.

### Adding a profile

A new vertical is a new profile folder. No code changes and no fork:

```bash
wpa paths                                    # shows where the bundled profiles and your own folder are
mkdir -p ~/Documents/web-presence-audits/_profiles/dentist-tx
cp "$(wpa paths | grep 'profile medspa-fl' | cut -f2)" ~/Documents/web-presence-audits/_profiles/dentist-tx/profile.yaml
```

Then edit it. Your own profiles are found first, so one named like a bundled profile replaces it.
`$WPA_PROFILES_DIR` moves the folder.

| Key | What it does |
|---|---|
| `name`, `description` | A label and who the profile is for. The **folder** name is what you pass to `--profile` |
| `categories` | The six areas (`seo`, `local`, `social`, `perf`, `sec`, `comp`) with a label and a weight each. Weights sum to 100 |
| `bands` | Score thresholds and their labels |
| `checklist` | The compliance rows every audit covers, each with the rule it is checked against |
| `local_checks` | The facts the local-search reviewer must establish for each site |
| `copy_rules` | Wording limits on any copy the reviewers recommend |
| `rubric_adaptation` | Optional: how to read the rubric's anchors for this kind of business |
| `method`, `footer` | The "How this was measured" text and the footer printed in every report |

The compliance checklist is the part that takes care. Write it for one trade in one jurisdiction,
cite the rule behind each row, and keep the "not legal advice" note in `method` and `footer`.

## audit.yaml

```yaml
schema: 1
profile: medspa-fl               # the weights, bands, checklist and method text come from here
date: 2026-04-13
label: re-audit                  # optional; names this audit next to another ("What changed since ...")
previous: ../2026-03-02          # optional; turns on the What-changed table and before/after columns
subject: northwind               # which site the audit is for; the other is the benchmark
sites:
  northwind:   {name: Northwind Aesthetics, short: Northwind, domain: northwind.example,
                url: https://www.northwind.example/, city: "Marlow Bay, FL", clinician: "Jane Doe, APRN"}
  brightwater: {...}
areas:                           # one entry per profile category, in any order
  sec:
    scores:
      northwind:   {score: 91, rationale: "<html>", change: "one line for the What-changed table"}
      brightwater: {score: 64, rationale: "...", measured: carried, reason: "not re-audited."}
    columns: [Check]             # header of the label column
    compare_previous: true       # the subject's report adds a previous-audit column, matched by row label
    rows:                        # shared: one row, a value per site; both PDFs read the same rows
      - {label: TLS versions, northwind: "1.2 and 1.3 only &mdash; A", brightwater: "1.0 and 1.1 still accepted &mdash; C"}
      - {label: "HSTS (both hosts, preload)", was: HSTS, ...}       # renamed since the previous audit
    notes: {northwind: ["<p>paragraph under the table</p>"], brightwater: []}
    warning: "comparability note from wpa collect (perf)"
    page_break: {brightwater: true}   # start this section on a new page in that site's report
  comp:
    checklist: true              # values are {status: ok|gap|unc, note: ...}
    rows: [{label: Privacy policy, northwind: {status: ok, note: "Published"}, brightwater: {status: ok, note: "..."}}]
report:                          # prose, per site
  northwind:
    verdict: "<html>"
    strengths: [...]
    gaps: [...]
    gaps_title: Biggest remaining gaps
    actions:
      title: Action plan
      columns: [Owner, Effort]   # item keys, lower-cased
      groups:
        - title: This week
          items: [{id: 1, text: "...", owner: Web, effort: 1 hour, status: done, status_note: "records live"}]
    closing: ["<p>...</p>"]
method_notes: ["extra paragraph for 'How this was measured'"]
```

`wpa check` validates the file, and so do `render` and `status`. `clinician` is
optional: leave it empty for a business with no named practitioner.

## Responsible use

- **Passive only.** The tool reads public pages, makes DNS lookups and normal TLS handshakes, and
  makes only the requests a browser would. It does not scan, probe or log in to anything, and it
  should stay that way. The crawl stops at 500 pages per site (`--max-pages`).
- **The compliance section is a risk screen, not legal advice.** Every report says so. Have an
  attorney confirm anything marked high-risk before anyone acts on it.
- **The benchmark's report names a real business, and often a real person.** It exists so you can see
  the comparison. It is not for publishing.
- **Rankings are approximate.** Searches run from wherever you are, not from the business's city.

## Development

```bash
git clone https://github.com/steerwellai/web-presence-audit && cd web-presence-audit
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q        # no network, no Chrome
claude plugin validate .
claude --plugin-dir .                # try the skill from your checkout
```

The CLI is in `src/wpa/`, the skill and its four reviewer prompts in `skills/audit/`. `CLAUDE.md` records
the design decisions and why they were made.

## Licence

Source-available under the [PolyForm Shield License 1.0.0](LICENSE). This is not an open-source
licence.

In plain words (the licence text is what counts, not this summary):

- You may read, run, change and share this software, for yourself or inside a business. Auditing
  your own company's web presence against a competitor is exactly what it is for.
- You may not use it to provide a product or service that competes with it, or with anything
  Steerwell AI provides using it. Providing web-presence audits to other people with this tool,
  paid or free, is that.

If you want to use it for client work, ask us for a commercial licence through
[steerwellai.com](https://www.steerwellai.com).

> Required Notice: Copyright (c) 2026 STEERWELL AI LLC (https://www.steerwellai.com)
>
> Licensor Line of Business: Steerwell AI web-presence audits and audit reports (https://www.steerwellai.com)

## Credits

Built by [Steerwell AI](https://www.steerwellai.com). We build AI agents for small businesses; this
is how we audit a client's web presence.

The reports embed [Inter](https://rsms.me/inter/) and
[Source Serif 4](https://github.com/adobe-fonts/source-serif), both under the SIL Open Font License
(texts in `src/wpa/render/static/fonts/`).
