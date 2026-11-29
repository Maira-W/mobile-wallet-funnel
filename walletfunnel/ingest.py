"""The raw files and their manifest.

data/raw holds the files the simulation is calibrated to, exactly as their sources published them: five quarterly branchless-banking
statistics releases of the State Bank of Pakistan (PDF) and a Global Findex extract from the World Bank's API (JSON). They were
first downloaded for portfolio project 1 and copied here unchanged; MANIFEST.json records each file's source, licence, retrieval
time and SHA-256 checksum. `verify` checks every file against it; `ingest --refresh` downloads them again from their sources.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import time
import urllib.request

from . import config

USER_AGENT = "walletfunnel/1.0 (portfolio data project; contact via the GitHub repository)"


def sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest() -> dict:
    return json.loads(config.MANIFEST.read_text(encoding="utf-8"))


def verify() -> list[str]:
    """Every problem found: a file missing, a different size, or a checksum that does not match."""
    problems = []
    for rel, entry in manifest()["files"].items():
        path = config.RAW / rel
        if not path.exists():
            problems.append(f"missing: {rel}")
        elif path.stat().st_size != entry["bytes"] or sha256(path) != entry["sha256"]:
            problems.append(f"changed: {rel}")
    return problems


def _get(url: str, attempts: int = 3) -> bytes:
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(url)


def _findex(existing: dict) -> bytes:
    """The same indicators and countries as the stored extract, fetched again from the World Bank API."""
    countries = sorted({item["country"] for items in existing.values() for item in items})
    out = {}
    for indicator in existing:
        url = f"https://api.worldbank.org/v2/country/{';'.join(countries)}/indicator/{indicator}?source=28&format=json&per_page=1000"
        rows = json.loads(_get(url))[1] or []
        out[indicator] = [{"country": r["countryiso3code"], "year": int(r["date"]), "value": r["value"]} for r in rows if r["value"] is not None]
        time.sleep(0.5)
    return (json.dumps(out, indent=1) + "\n").encode("utf-8")


def run(refresh: bool = False) -> None:
    """Without --refresh, only check the files. With it, download each again and update the manifest."""
    if not refresh:
        problems = verify()
        print("\n".join(problems) if problems else "[ingest] every raw file is present and matches the manifest (use --refresh to download again)")
        return
    m = manifest()
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%MZ")
    for rel, entry in m["files"].items():
        path = config.RAW / rel
        print(f"[ingest] {rel}", flush=True)
        if rel.endswith(".pdf"):
            data = _get(entry["source"])
            if not data.startswith(b"%PDF"):
                raise RuntimeError(f"{entry['source']} did not return a PDF (the site may block automated requests)")
        else:
            data = _findex(json.loads(path.read_text(encoding="utf-8")))
        path.write_bytes(data)
        entry.update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), retrieved_utc=now)
        entry.pop("copied_from", None)
    config.MANIFEST.write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
