"""No network, no Chrome: model, renderer HTML, guard, parser and CLI skeleton."""
import json
import shutil
from pathlib import Path

import pytest
import yaml

from wpa import config
from wpa.cli import main
from wpa.collect.crawl import analyse
from wpa.collect.lighthouse import comparability, previous_index
from wpa.model import Audit, AuditError, Profile
from wpa.render.report import Report

FIX = Path(__file__).parent / "fixtures" / "acme"


@pytest.fixture(autouse=True)
def no_user_profiles(tmp_path, monkeypatch):
    """Tests see only the bundled profiles, whatever the person running them keeps in their own folder."""
    monkeypatch.setenv("WPA_PROFILES_DIR", str(tmp_path / "no-profiles"))


@pytest.fixture
def cur():
    return Audit.load(FIX / "2026-02-01")


def test_totals_and_bands(cur):
    # now 60*25+20*25+40*10+90*10+95*15+50*15 = 5475 -> 55; before 40,..,50,50 = 4300 -> 43
    assert cur.total("acme") == 55 and cur.band("acme") == "Developing"
    assert cur.previous.total("acme") == 43 and cur.previous.band("acme") == "Needs work"
    assert cur.total("bench") == 71 and cur.band("bench") == "Competitive"


def test_changes_mark_carried_and_changed(cur):
    ch = {c["key"]: c for c in cur.changes("acme")}
    assert ch["seo"]["previous"] == 40 and ch["seo"]["current"] == 60 and ch["seo"]["change"] == "Titles fixed"
    assert ch["local"]["carried"] and ch["local"]["change"].startswith("Not re-measured")


def test_renamed_row_finds_previous_value(cur):
    assert cur.previous_row("sec", "Email anti-spoofing (SPF, DMARC, MX)", "acme") == "F"


def test_validation_errors(tmp_path, cur):
    d = tmp_path / "bad"
    shutil.copytree(FIX / "2026-01-01", d)
    data = yaml.safe_load((d / "audit.yaml").read_text())
    data["areas"]["seo"]["scores"]["acme"] = {"score": 140}
    data["areas"]["local"]["scores"]["acme"].update(measured="carried")
    data["areas"]["comp"]["rows"][0]["acme"] = {"status": "maybe"}
    (d / "audit.yaml").write_text(yaml.safe_dump(data))
    with pytest.raises(AuditError) as e:
        Audit.load(d)
    msg = str(e.value)
    assert "seo.scores.acme.score" in msg and "carried scores need a reason" in msg and "status" in msg


def test_subject_report_shows_changes_and_before_after(cur):
    html = Report(cur, "acme").html()
    assert "What changed since first audit" in html
    assert "Acme, first audit" in html and "Acme, re-audit" in html      # compare_previous columns
    assert "Not re-measured this time: nothing changed." in html          # carried local area
    assert '<span class="pill ok">Done</span> records live' in html        # action status
    assert ">55<" in html and "data:font/woff2;base64," in html           # ring score; fonts embedded


def test_benchmark_report_uses_the_same_rows(cur):
    subj, bench = Report(cur, "acme").html(), Report(cur, "bench").html()
    for text in ("60 pages", "36 pages"):
        assert text in subj and text in bench
    assert "What changed" not in bench or "Bench" in bench                # changes table is per site
    assert "Compared with Acme Aesthetics" in bench


def test_comparability_guard():
    assert comparability(1954, 1760) is None                              # within 25%
    note = comparability(896, 1760)                                       # a machine half as fast as last time
    assert note and "not comparable" in note


def test_previous_index_reads_raw_lighthouse(tmp_path):
    (tmp_path / "lh.json").write_text(json.dumps({"environment": {"benchmarkIndex": 1346.5}}))
    (tmp_path / "other.json").write_text(json.dumps({"x": 1}))
    assert previous_index(tmp_path) == 1346.5


def test_analyse_page():
    html = """<html lang="en"><head><title>Lips in Town | X</title><meta name="description" content="d">
    <script type="application/ld+json">{"@graph":[{"@type":"MedicalWebPage"},{"@type":"BreadcrumbList"}]}</script></head>
    <body><h1>Lips</h1><h2>Q?</h2><a href="/treatments/lips/">l</a><p>one two three</p></body></html>"""
    r = analyse(html)
    assert r["title"] == "Lips in Town | X" and r["h2n"] == 1 and r["ld"] == ["BreadcrumbList", "MedicalWebPage"]
    assert "/treatments/lips/" in r["internal_links"] and r["wc"] >= 3


def test_new_creates_a_valid_skeleton(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("WPA_AUDITS_DIR", str(tmp_path))
    main(["new", "https://www.acme.example/", "--benchmark", "https://bench.example/"])
    d = Path(capsys.readouterr().out.strip())
    a = Audit.load(d)
    assert a.subject == "acme" and [r["label"] for r in a.area("comp")["rows"]][0].startswith("Licence type")


def test_user_profile_overrides_bundled(tmp_path, monkeypatch):
    monkeypatch.setenv("WPA_PROFILES_DIR", str(tmp_path))
    src = config.BUNDLED_PROFILES_DIR / "medspa-fl" / "profile.yaml"
    (tmp_path / "medspa-fl").mkdir()
    (tmp_path / "medspa-fl" / "profile.yaml").write_text(src.read_text().replace("label: Strong", "label: Mine"))
    assert Profile.load("medspa-fl").band(90) == "Mine"
    assert config.available_profiles()["medspa-fl"].parent.parent == tmp_path


def test_a_profile_of_your_own_needs_no_code(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("WPA_PROFILES_DIR", str(tmp_path / "mine"))
    monkeypatch.setenv("WPA_AUDITS_DIR", str(tmp_path / "audits"))
    src = (config.BUNDLED_PROFILES_DIR / "medspa-fl" / "profile.yaml").read_text()
    (tmp_path / "mine" / "dentist-tx").mkdir(parents=True)
    (tmp_path / "mine" / "dentist-tx" / "profile.yaml").write_text(src.replace("Privacy policy", "Privacy notice"))
    main(["new", "https://www.a.example/", "--benchmark", "https://b.example/", "--profile", "dentist-tx"])
    a = Audit.load(Path(capsys.readouterr().out.strip()))
    assert a.data["profile"] == "dentist-tx" and "Privacy notice" in [r["label"] for r in a.area("comp")["rows"]]
    assert sorted(p.parent.name for p in config.BUNDLED_PROFILES_DIR.glob("*/profile.yaml")) == ["medspa-fl"]


def test_unknown_profile_lists_what_exists(tmp_path, monkeypatch):
    monkeypatch.setenv("WPA_PROFILES_DIR", str(tmp_path))
    with pytest.raises(AuditError) as e:
        Profile.load("dentist-tx")
    assert "medspa-fl" in str(e.value) and str(tmp_path) in str(e.value)


def test_rubric_is_packaged():
    assert config.RUBRIC.exists() and "Scoring rubric" in config.RUBRIC.read_text()


def test_paths_lists_rubric_and_profiles(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("WPA_AUDITS_DIR", str(tmp_path))
    main(["paths"])
    out = dict(l.split("\t", 1) for l in capsys.readouterr().out.splitlines())
    assert out["audits"] == str(tmp_path) and out["rubric"].endswith("rubric.md")
    assert out["profile medspa-fl"].endswith("medspa-fl/profile.yaml")


def test_doctor_names_a_missing_tool(monkeypatch, capsys):
    monkeypatch.setattr("shutil.which", lambda n: None if n == "dig" else "/usr/bin/" + n)
    with pytest.raises(SystemExit) as e:
        main(["doctor"])
    out = capsys.readouterr().out
    assert e.value.code == 1 and "MISSING  dig" in out and "DNS" in out and "ok       curl" in out


def test_chrome_is_found_off_the_path(tmp_path, monkeypatch):
    from wpa.render import pdf
    monkeypatch.setattr("shutil.which", lambda n: None)
    app = tmp_path / "Google Chrome"
    app.write_text("")
    monkeypatch.setattr(pdf, "CHROME_APP_PATHS", [str(app)])
    assert pdf.find_chrome() == str(app)                                  # a macOS app bundle
    mine = tmp_path / "my-chrome"
    mine.write_text("")
    monkeypatch.setenv("WPA_CHROME", str(mine))
    assert pdf.find_chrome() == str(mine)                                 # the user's own choice wins
    monkeypatch.setenv("WPA_CHROME", "/no/such/chrome")
    assert pdf.find_chrome() is None                                      # a wrong path is reported, not papered over
    monkeypatch.delenv("WPA_CHROME")
    monkeypatch.setattr(pdf, "CHROME_APP_PATHS", [])
    assert pdf.find_chrome() is None


def test_tls_check_runs_openssl_directly(monkeypatch):
    """No `timeout` binary in front of openssl: macOS does not ship one."""
    import subprocess
    from wpa.collect import security
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, 0, stdout="New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384\n")

    monkeypatch.setattr(subprocess, "run", run)
    assert security.tls("a.example")["tls1_3"] is True
    assert len(calls) == 4 and all(c[0] == "openssl" and kw.get("timeout") for c, kw in calls)

    def hang(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    monkeypatch.setattr(subprocess, "run", hang)
    assert security.tls("a.example") == {"tls1": False, "tls1_1": False, "tls1_2": False, "tls1_3": False}


EX = Path(__file__).parents[1] / "examples" / "northwind-aesthetics"


def test_sample_audit_loads_and_scores():
    a = Audit.load(EX / "2026-04-13")
    assert (a.previous.total("northwind"), a.total("northwind"), a.total("brightwater")) == (51, 68, 72)
    assert a.band("northwind") == "Developing" and a.band("brightwater") == "Competitive"
    html = Report(a, "northwind").html()
    assert "invented" in html and "What changed since" in html
    for audit in (a, a.previous):
        for site in audit.sites:
            assert audit.data["report"][site]["verdict"].startswith("<b>Sample report: both businesses are invented.</b>")
    assert all(len(a.area(k).get("rows") or []) >= 4 for k in a.profile.keys)
    assert [r["label"] for r in a.area("comp")["rows"]][:15] == [r["label"] for r in a.profile.checklist]


def _openssl(stdout="", stderr=""):
    import subprocess
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        out, err = (stdout(cmd), stderr(cmd)) if callable(stdout) else (stdout, stderr)
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr=err)
    return calls, run


def test_old_tls_versions_are_offered_with_legacy_ciphers(monkeypatch):
    """OpenSSL 3 refuses to offer TLS 1.0/1.1 at its default security level, which reads as 'the site refused'."""
    import subprocess
    from wpa.collect import security
    calls, run = _openssl("New, TLSv1, Cipher is AES256-SHA\n")
    monkeypatch.setattr(subprocess, "run", run)
    assert security.tls("a.example")["tls1"] is True
    old = [c for c in calls if "-tls1" in c or "-tls1_1" in c]
    new = [c for c in calls if "-tls1_2" in c or "-tls1_3" in c]
    assert all("ALL:@SECLEVEL=0" in c for c in old) and not any("-cipher" in c for c in new)


def test_a_tls_version_this_openssl_cannot_speak_is_unknown_not_refused(monkeypatch):
    import subprocess
    from wpa.collect import security
    calls, run = _openssl(lambda c: "" if "-tls1" in c else "New, TLSv1.3, Cipher is X\n",
                          lambda c: "error:0A0000BF:SSL routines::no protocols available\n" if "-tls1" in c else "")
    monkeypatch.setattr(subprocess, "run", run)
    res = security.tls("a.example")
    assert res["tls1"] is None and res["tls1_3"] is True


def test_tls_check_retries_without_the_cipher_flag_where_it_is_unknown(monkeypatch):
    """LibreSSL (macOS) has no @SECLEVEL."""
    import subprocess
    from wpa.collect import security
    calls, run = _openssl(lambda c: "" if "-cipher" in c else "New, TLSv1, Cipher is AES256-SHA\n",
                          lambda c: "error setting cipher list\n" if "-cipher" in c else "")
    monkeypatch.setattr(subprocess, "run", run)
    assert security.tls("a.example")["tls1"] is True and len(calls) == 6


def test_fetch_survives_an_unreachable_host(monkeypatch):
    import urllib.error
    import urllib.request
    from wpa.collect import crawl

    def boom(*a, **kw):
        raise urllib.error.URLError("Name or service not known")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    assert crawl.fetch("https://gone.example/") == (0, "https://gone.example/", "")


def test_crawl_stops_at_max_pages_and_says_so(tmp_path, monkeypatch):
    from wpa.collect import crawl
    urls = [f"https://s.example/p{i}" for i in range(5)] + ["https://s.example/" + "x" * 400]
    monkeypatch.setattr(crawl, "sitemap_urls", lambda base: urls)
    monkeypatch.setattr(crawl, "fetch", lambda u, timeout=20: (200, u, "<html><body><p>one two</p></body></html>"))
    summ = crawl.crawl("s", "https://s.example", tmp_path, max_pages=2)
    assert (summ["sitemap_urls"], summ["crawled"], summ["truncated"]) == (6, 2, True)
    assert len((tmp_path / "s.jsonl").read_text().splitlines()) == 2
    summ = crawl.crawl("s", "https://s.example", tmp_path, max_pages=500)                # the 400-character URL
    assert summ["crawled"] == 6 and not summ["truncated"] and max(len(p.name) for p in (tmp_path / "s").iterdir()) < 200


def test_lighthouse_runs_the_chrome_doctor_found(tmp_path, monkeypatch):
    import subprocess
    from wpa.collect import lighthouse
    from wpa.render import pdf
    seen = {}

    def run(cmd, **kw):
        seen.update(env=kw.get("env") or {})
        out = next(a.split("=", 1)[1] for a in cmd if a.startswith("--output-path="))
        Path(out).write_text(json.dumps({
            "categories": {k: {"score": 0.9} for k in ("performance", "accessibility", "best-practices", "seo")},
            "audits": {k: {"numericValue": 1000} for k in ("largest-contentful-paint", "total-blocking-time", "total-byte-weight")},
            "configSettings": {"formFactor": "mobile"}, "environment": {"benchmarkIndex": 1500}}))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(pdf, "find_chrome", lambda: "/x/my chrome")
    assert lighthouse.run_once("https://a.example/", tmp_path / "lh.json")["performance"] == 90
    assert seen["env"].get("CHROME_PATH") == "/x/my chrome"


def test_ordinary_failures_are_one_line_not_a_traceback(tmp_path, monkeypatch):
    import subprocess
    from wpa.render import pdf
    with pytest.raises(SystemExit) as e:                                   # a folder that is not an audit
        main(["collect", str(tmp_path)])
    assert "no audit.yaml" in str(e.value)
    d = tmp_path / "a"
    shutil.copytree(FIX, d)
    monkeypatch.setattr(pdf, "find_chrome", lambda: None)
    with pytest.raises(SystemExit) as e:                                   # no Chrome to print with
        main(["render", str(d / "2026-02-01")])
    assert "Chrome" in str(e.value) and "WPA_CHROME" in str(e.value)

    def fail(cmd, **kw):
        raise subprocess.CalledProcessError(1, cmd, output="", stderr="line one\nChrome crashed\n")
    monkeypatch.setattr(pdf, "find_chrome", lambda: "/x/chrome")
    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(SystemExit) as e:                                   # the tool itself failed: show why
        main(["render", str(d / "2026-02-01")])
    assert "Chrome crashed" in str(e.value)
