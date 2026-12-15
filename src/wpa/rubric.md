# Scoring rubric

Each area is scored 0–100 **relative to what a well-run business of the profile's kind could
reasonably achieve** (for `medspa-fl`: a well-run single-provider medspa), then weighted by the
profile. These anchors keep scores consistent between auditors, sessions and re-audits. Score
between anchors by judgment, and write the rationale so another auditor would land within about
5 points.

**Rules**
- **Evidence only.** No score without evidence gathered in this audit or explicitly carried forward
  from the previous one (`measured: carried`, with the reason).
- **Symmetry.** Score the subject and the benchmark by the same standard, in the same session.
- **Re-audits change only what changed.** If nothing in an area was touched and nothing outside it
  moved, carry the score forward rather than re-judging it.
- **The rationale names the drivers:** the two or three facts that most set the number, including
  what holds it back.

## On-site SEO & content (`seo`)
| Score | Looks like |
|---|---|
| 95 | Page per service and per location intent with 700+ words, question headings and FAQ; linked structured data on every page (business, clinician with credential, reviewed-by dates, services, breadcrumbs); regular expert-written content; trust pages (about, visit, reviews); home title with service + city; Search Console live |
| 75 | Most services have deep pages; structured data on key pages; home title and internal linking correct; some content cadence |
| 50 | Pages exist for the main services but are thin (~200–300 words); structured data partial; crawlable navigation; basic metadata right |
| 25 | A few thin pages; key pages unlinked or uncrawlable; no structured data beyond the home page; title without service or city |

## Local search & reputation (`local`)
| Score | Looks like |
|---|---|
| 95 | Claimed, complete Google profile; 100+ recent reviews, answered; NAP identical everywhere; in the map pack for the main treatment + city; local press and chamber links |
| 75 | Claimed profile with dozens of reviews; NAP mostly consistent; ranking on page 1 or edge of the map pack |
| 50 | Claimed profile, 10–30 reviews, a few NAP inconsistencies, not ranking yet |
| 25 | Profile unclaimed or bare, under 5 reviews, wrong details on major directories |

Reputation is judged against the *local* competition: note the review counts of the businesses
actually in the map pack for that city.

## Social media (`social`)
| Score | Looks like |
|---|---|
| 95 | Active on the platforms the clientele uses, weekly posting, bios link to the site, highlights per service, real engagement |
| 50 | One active platform; bio links to a booking tool rather than the site; others dormant |
| 25 | Sporadic posting, minimal following, broken or missing links |

## Site speed & accessibility (`perf`)
| Score | Looks like |
|---|---|
| 95 | Lighthouse mobile 90+ on performance, accessibility, best practices and SEO; light pages (<500 KB); no blocking third-party scripts |
| 75 | 80s across the board; one heavy script or image |
| 50 | Performance in the 50s–60s or accessibility failures a user would hit |

Lab numbers are only comparable within a session. Across audits, check the comparability note
from `wpa collect`. If the machine speed differs, judge by the subject against the benchmark
measured in the same session, and leave the score alone unless something on the site changed.

## DNS, email & web security (`sec`)
| Score | Looks like |
|---|---|
| 95 | SPF/DMARC at reject (or a null-MX posture for a domain that sends no mail); TLS 1.2+ only; HSTS with preload on every host; DNSSEC active; CAA; enforcing CSP; no leaky headers; IPv6 |
| 65 | Mixed: good TLS or headers, but the domain can be spoofed in email, or TLS 1.0/1.1 still accepted |
| 40 | Spoofable, old TLS, no HSTS on the bare domain, no DNSSEC/CAA, no CSP |

Grades per check (A–F) go in the table; the score summarises them.

## Regulatory compliance (`comp`)
| Score | Looks like |
|---|---|
| 95 | Every profile checklist row OK or genuinely not applicable; privacy policy matches actual tracking; required notices (e.g. good-faith estimate) published |
| 70 | No high-risk gaps; one or two missing documents or unclear facts |
| 50 | No drug/device claims problems, but required pages missing |
| 30 | A live high-risk claim (unapproved drug use, false "non-invasive", misleading credentials) or a privacy policy contradicted by trackers |

"Unclear" rows depend on facts only the business has (supervision agreements, product sources,
insurance billing). They cap the score in the 80s until answered, but do not sink it.
