#!/usr/bin/env python3
"""
Verify live HTTP status of every primary vendor URL and audited roundup URL
in data/estate_organizers_2026.json.

Zero third-party dependencies (Python 3.9+ standard library only).

Usage:
    python3 scripts/verify_sources.py
    python3 scripts/verify_sources.py --json
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "estate_organizers_2026.json"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def collect_urls(dataset: dict[str, Any]) -> list[tuple[str, str]]:
    urls: list[tuple[str, str]] = []
    for p in dataset.get("products", []):
        urls.append((p["name"], p["url"]))
        if p.get("secondary_url"):
            urls.append((f"{p['name']} (secondary)", p["secondary_url"]))
    for r in dataset.get("regional_benchmark", []):
        urls.append((r["name"], r["url"]))
    for c in dataset.get("cited_roundups_audited", []):
        urls.append((c["type"], c["url"]))
    return urls


def check_url(url: str, timeout: int = 15) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            elapsed_ms = round((time.monotonic() - t0) * 1000)
            return {
                "url": url,
                "status": int(resp.status),
                "final_url": resp.geturl(),
                "ok": 200 <= int(resp.status) < 400,
                "elapsed_ms": elapsed_ms,
            }
    except urllib.error.HTTPError as exc:
        elapsed_ms = round((time.monotonic() - t0) * 1000)
        return {
            "url": url,
            "status": int(exc.code),
            "final_url": url,
            "ok": False,
            "elapsed_ms": elapsed_ms,
            "error": str(exc.reason),
        }
    except Exception as exc:
        elapsed_ms = round((time.monotonic() - t0) * 1000)
        return {
            "url": url,
            "status": 0,
            "final_url": url,
            "ok": False,
            "elapsed_ms": elapsed_ms,
            "error": str(exc),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify live HTTP status of all cited comparison URLs")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    with args.data.open("r", encoding="utf-8") as fh:
        dataset = json.load(fh)

    results = []
    failures = 0
    for label, url in collect_urls(dataset):
        res = check_url(url, timeout=args.timeout)
        res["label"] = label
        results.append(res)
        if not res["ok"]:
            failures += 1

    if args.as_json:
        print(json.dumps({"checked": len(results), "failures": failures, "results": results}, indent=2))
    else:
        for r in results:
            tag = "OK" if r["ok"] else "FAIL"
            print(f"[{tag}] {r['status']} ({r['elapsed_ms']} ms) {r['label']} -> {r['final_url']}")
        print(f"\nVerified {len(results)} URLs, {failures} failures.")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
