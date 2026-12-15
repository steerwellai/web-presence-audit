"""Fetch every URL in a site's sitemap and parse each page.

The fields recorded per page are fixed: a re-audit compares its evidence with the previous audit's,
so renaming or dropping one breaks that comparison.
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import urllib.error
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 wpa-audit"


def fetch(url: str, timeout: int = 20) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, e.read().decode("utf-8", "replace") if e.fp else ""
    except (urllib.error.URLError, OSError, ValueError):
        return 0, url, ""            # unreachable, timed out, or not a URL: one bad row, not a dead crawl


def sitemap_urls(base: str) -> list[str]:
    """URLs from the sitemap(s) named in robots.txt, else /sitemap.xml. Follows one level of sitemap index."""
    base = base.rstrip("/")
    _, _, robots = fetch(base + "/robots.txt")
    maps = re.findall(r"(?im)^sitemap:\s*(\S+)", robots) or [base + "/sitemap.xml"]
    urls: list[str] = []
    for m in maps:
        _, _, xml = fetch(m)
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
        if "<sitemapindex" in xml:
            for sub in locs:
                _, _, x2 = fetch(sub)
                urls += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", x2)
        else:
            urls += locs
    return list(dict.fromkeys(urls))


def _types(o) -> list[str]:
    if isinstance(o, dict):
        r = []
        if "@type" in o:
            r.append(o["@type"] if isinstance(o["@type"], str) else "/".join(o["@type"]))
        for v in o.values():
            r += _types(v)
        return r
    if isinstance(o, list):
        r = []
        for i in o:
            r += _types(i)
        return r
    return []


def analyse(html: str) -> dict:
    s = BeautifulSoup(html, "html.parser")
    g = lambda sel, attr="content": s.select_one(sel).get(attr) if s.select_one(sel) else None
    t = s.title.string.strip() if s.title and s.title.string else None
    md = g("meta[name=description]")
    hl = [(l.get("hreflang"), l.get("href")) for l in s.select("link[rel=alternate][hreflang]")]
    h1 = [x.get_text(" ", strip=True) for x in s.find_all("h1")]
    h2 = [x.get_text(" ", strip=True) for x in s.find_all("h2")]
    imgs = s.find_all("img")
    ld: list[str] = []
    for x in s.find_all("script", type="application/ld+json"):
        try:
            ld += _types(json.loads(x.string))
        except Exception:
            ld.append("ERR")
    og = {m.get("property"): m.get("content") for m in s.select('meta[property^="og:"]')}
    links = [a.get("href") for a in s.find_all("a", href=True)]
    s2 = BeautifulSoup(html, "html.parser")
    for x in s(["script", "style", "noscript"]):
        x.decompose()
    body = s.body.get_text(" ", strip=True) if s.body else ""
    return dict(
        title=t, tlen=len(t or ""), desc=md, dlen=len(md or ""), canon=g("link[rel=canonical]", "href"),
        hreflang=len(hl), h1=h1, h2n=len(h2), h2=h2[:8], wc=len(body.split()), imgs=len(imgs),
        noalt=sum(1 for i in imgs if "alt" not in (i.attrs or {})), lazy=sum(1 for i in imgs if (i.attrs or {}).get("loading") == "lazy"),
        ld=sorted(set(ld)), og=list(og.keys()), links=len(links), internal_links=sorted({l for l in links if l.startswith("/")}),
        lang=s2.html.get("lang") if s2.html else None, robots=g("meta[name=robots]"),
        scripts=len(s2.find_all("script", src=True)),
    )


MAX_PAGES = 500     # a sitemap can list tens of thousands of URLs; an audit does not need them and the site did not ask for it


def page_filename(url: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9]+", "_", url.split("://", 1)[-1]).strip("_")
    if len(stem) > 150:
        stem = stem[:150] + "_" + hashlib.sha1(url.encode()).hexdigest()[:8]
    return stem + ".html"


def crawl(site_key: str, base: str, out: Path, max_pages: int = MAX_PAGES) -> dict:
    pages_dir = out / site_key
    pages_dir.mkdir(parents=True, exist_ok=True)
    listed = sitemap_urls(base)
    urls = listed[:max_pages]
    rows = []
    for u in urls:
        code, final, html = fetch(u)
        (pages_dir / page_filename(u)).write_text(html)
        r = analyse(html) if html else {}
        rows.append(dict(url=u, status=code, final_url=final, **r))
    (out / f"{site_key}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    ok = [r for r in rows if r.get("status") == 200 and "wc" in r]
    wcs = [r["wc"] for r in ok]
    summary = dict(site=site_key, base=base, sitemap_urls=len(listed), crawled=len(urls), truncated=len(listed) > len(urls), ok=len(ok),
                   non_200=[(r["url"], r["status"]) for r in rows if r.get("status") != 200],
                   words_median=statistics.median(wcs) if wcs else None, words_min=min(wcs, default=None),
                   words_max=max(wcs, default=None), h2_median=statistics.median([r["h2n"] for r in ok]) if ok else None,
                   ld_types=sorted({t for r in ok for t in r["ld"]}),
                   pages_with_ld=sum(1 for r in ok if r["ld"]),
                   home=next((r for r in rows if r["url"].rstrip("/") == base.rstrip("/") or r["url"].rstrip("/").count("/") == 2), None))
    (out / f"{site_key}.summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    return summary
