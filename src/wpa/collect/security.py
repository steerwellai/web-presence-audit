"""Passive DNS, email-auth, TLS and header checks. Nothing here scans or probes.

Every check is something a browser or a resolver does anyway: public DNS lookups, one TLS
handshake per protocol version, and a HEAD-style request per host.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

HEADERS = ("strict-transport-security", "content-security-policy", "x-frame-options", "x-content-type-options",
           "referrer-policy", "permissions-policy", "server")


def sh(*cmd: str, timeout: int = 15) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def dig(name: str, rtype: str, server: str = "1.1.1.1") -> list[str]:
    out = sh("dig", "+short", rtype, name, f"@{server}")
    return [l for l in out.splitlines() if l]


LEGACY_TLS = ("tls1", "tls1_1")
LEGACY_CIPHERS = "ALL:@SECLEVEL=0"   # OpenSSL 3 will not even offer TLS 1.0/1.1 at its default security level
CANNOT_TEST = re.compile(r"no protocols available|no ciphers available|unknown option|unrecognized flag|option unknown", re.I)


def _handshake(host: str, version: str, legacy_ciphers: bool) -> tuple[str, str]:
    cmd = ["openssl", "s_client", f"-{version}", "-connect", f"{host}:443", "-servername", host]
    if legacy_ciphers:
        cmd += ["-cipher", LEGACY_CIPHERS]
    try:
        r = subprocess.run(cmd, input="", capture_output=True, text=True, timeout=8)
    except subprocess.TimeoutExpired:
        return "", ""
    return r.stdout or "", r.stderr or ""


def tls(host: str) -> dict:
    """Per protocol version: True (the host accepted it), False (it refused), None (this OpenSSL cannot test it).

    None matters: "this machine could not offer TLS 1.0" must never be reported as "the site refuses TLS 1.0".
    """
    res: dict[str, bool | None] = {}
    for v in ("tls1", "tls1_1", "tls1_2", "tls1_3"):
        out, err = _handshake(host, v, v in LEGACY_TLS)
        if v in LEGACY_TLS and "cipher list" in err.lower() and "New," not in out:
            out, err = _handshake(host, v, False)          # LibreSSL has no @SECLEVEL
        line = next((l for l in out.splitlines() if l.startswith("New,")), "")
        accepted = bool(line) and "(NONE)" not in line
        res[v] = None if not accepted and CANNOT_TEST.search(err) else accepted
    return res


def headers(url: str) -> dict:
    out = sh("curl", "-sS", "-o", "/dev/null", "-D", "-", "--max-time", "15", url)
    h = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            h.setdefault(k.strip().lower(), v.strip())
    status = next((l for l in out.splitlines() if l.startswith("HTTP/")), "")
    leaks = sorted(k for k in h if k.startswith(("x-goog", "x-guploader", "x-powered-by", "x-amz")))
    return {"status": status, **{k: h.get(k) for k in HEADERS}, "leaky_headers": leaks}


def check(domain: str) -> dict:
    if not shutil.which("dig") or not shutil.which("openssl"):
        raise RuntimeError("dig and openssl are required for the security checks")
    www = f"www.{domain}"
    tld = domain.rsplit(".", 1)[-1]
    tld_ns = (dig(f"{tld}.", "NS") or [""])[0].rstrip(".")
    txt = dig(domain, "TXT")
    return {
        "domain": domain,
        "mx": dig(domain, "MX"),
        "spf": [t for t in txt if "v=spf1" in t],
        "dmarc": dig(f"_dmarc.{domain}", "TXT"),
        "caa": dig(domain, "CAA"),
        "ds_at_registry": dig(domain, "DS", tld_ns) if tld_ns else [],
        "dnskey": [l.split()[0:3] for l in dig(domain, "DNSKEY")],
        "aaaa": {"apex": dig(domain, "AAAA"), "www": dig(www, "AAAA")},
        "tls": {"apex": tls(domain), "www": tls(www)},
        "headers": {"apex": headers(f"https://{domain}/"), "www": headers(f"https://{www}/")},
        "http_redirect": {"www": headers(f"http://{www}/").get("status")},
        "rdap": rdap(domain),
    }


def rdap(domain: str) -> dict:
    raw = sh("curl", "-sL", "--max-time", "15", f"https://rdap.org/domain/{domain}")
    try:
        d = json.loads(raw)
    except Exception:
        return {}
    reg = next((e for e in d.get("entities", []) if "registrar" in e.get("roles", [])), {})
    name = next((x[3] for x in (reg.get("vcardArray") or [None, []])[1] if x[0] == "fn"), None)
    return {"registrar": name, "dnssec_signed": (d.get("secureDNS") or {}).get("delegationSigned"),
            "status": d.get("status", [])}


def collect(domains: dict[str, str], out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    res = {k: check(d) for k, d in domains.items()}
    (out / "security.json").write_text(json.dumps(res, indent=1))
    return res
