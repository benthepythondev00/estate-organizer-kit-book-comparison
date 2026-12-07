#!/usr/bin/env python3
"""
Transparent 1-year, 3-year, and 5-year Total Cost of Ownership (TCO) and
buyer-scenario fit calculator for estate organizer kits, books, software,
and cloud vaults.

Zero third-party dependencies (Python 3.9+ standard library only).

Usage:
    python3 scripts/tco_and_fit_benchmark.py
    python3 scripts/tco_and_fit_benchmark.py --profile need-legal-will
    python3 scripts/tco_and_fit_benchmark.py --all --format json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "estate_organizers_2026.json"

# Transparent scoring weights per buyer scenario.
# Different buyer profiles intentionally surface different winners.
SCENARIOS: dict[str, dict[str, Any]] = {
    "need-legal-will": {
        "label": "Need legally binding US will, trust, or POA",
        "weights": {
            "creates_legal_documents": 10.0,
            "offline_local_files": 1.5,
            "low_5yr_cost": 1.0,
        },
    },
    "physical-paper-originals": {
        "label": "Store thick stacks of physical paper originals in a labeled box",
        "weights": {
            "physical_storage_included": 10.0,
            "offline_local_files": 2.0,
            "zero_recurring_fee": 2.0,
        },
    },
    "offline-fillable-spreadsheet": {
        "label": "Offline fillable PDF + auto-calculating Excel/Sheets asset ledger (no cloud fee)",
        "weights": {
            "fillable_digital_pdf": 4.0,
            "auto_calculating_spreadsheet": 5.0,
            "offline_local_files": 3.0,
            "zero_recurring_fee": 2.5,
            "low_5yr_cost": 1.5,
        },
    },
    "non-us-regional": {
        "label": "Need UK, Canadian, or Australian country-specific paperwork prompts",
        "weights": {
            "multi_region_editions": 10.0,
            "fillable_digital_pdf": 2.5,
            "zero_recurring_fee": 1.5,
            "low_5yr_cost": 1.5,
        },
    },
    "pen-and-paper-gift": {
        "label": "Inexpensive ready-to-write hardcover book or gift with zero computer setup",
        "weights": {
            "bound_paper_workbook": 8.0,
            "zero_recurring_fee": 2.0,
            "low_5yr_cost": 3.0,
        },
    },
    "cloud-family-collaboration": {
        "label": "Cloud web/mobile vault with remote family sharing across cities",
        "weights": {
            "cloud_collaboration": 8.0,
            "is_cloud_vault": 4.0,
            "low_5yr_cost": 1.0,
        },
    },
}


def load_dataset(path: Path = DEFAULT_DATA) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def calc_tco(product: dict[str, Any], years: int, include_optional_renewal: bool = False) -> float:
    """Calculate total USD cost over N years.

    Year 1 is always covered by upfront_usd. Subsequent (years - 1) years add
    annual_renewal_usd when renewal is required, or when include_optional_renewal=True.
    """
    if years < 1:
        raise ValueError("years must be >= 1")
    upfront = float(product["upfront_usd"])
    annual = float(product.get("annual_renewal_usd", 0.0))
    required = bool(product.get("renewal_required_to_keep_access", False))
    extra_years = max(0, years - 1)
    if required or include_optional_renewal:
        return round(upfront + annual * extra_years, 2)
    return round(upfront, 2)


def score_product(product: dict[str, Any], weights: dict[str, float]) -> float:
    tco_5yr = calc_tco(product, 5, include_optional_renewal=False)
    # Normalize low 5-year cost into [0.0, 1.0] against $600 benchmark ceiling.
    low_cost_score = max(0.0, min(1.0, 1.0 - (tco_5yr / 600.0)))
    features = {
        "creates_legal_documents": 1.0 if product.get("creates_legal_documents") else 0.0,
        "fillable_digital_pdf": 1.0 if product.get("fillable_digital_pdf") else 0.0,
        "auto_calculating_spreadsheet": 1.0 if product.get("auto_calculating_spreadsheet") else 0.0,
        "physical_storage_included": 1.0 if product.get("physical_storage_included") else 0.0,
        "offline_local_files": 1.0 if product.get("offline_local_files") else 0.0,
        "multi_region_editions": 1.0 if product.get("multi_region_editions") else 0.0,
        "cloud_collaboration": 1.0 if product.get("cloud_collaboration") else 0.0,
        "bound_paper_workbook": 1.0 if product.get("category") == "bound_paper_workbook" else 0.0,
        "is_cloud_vault": 1.0 if product.get("category") == "cloud_subscription_vault" else 0.0,
        "zero_recurring_fee": 0.0 if product.get("renewal_required_to_keep_access") else 1.0,
        "low_5yr_cost": low_cost_score,
    }
    total = sum(features.get(k, 0.0) * w for k, w in weights.items())
    return round(total, 2)


def rank_scenario(products: list[dict[str, Any]], profile_key: str) -> list[dict[str, Any]]:
    cfg = SCENARIOS[profile_key]
    rows = []
    for p in products:
        rows.append(
            {
                "id": p["id"],
                "name": p["name"],
                "owner_product": bool(p.get("owner_product", False)),
                "score": score_product(p, cfg["weights"]),
                "upfront_usd": float(p["upfront_usd"]),
                "tco_5yr_usd": calc_tco(p, 5),
                "url": p["url"],
            }
        )
    rows.sort(key=lambda r: (-r["score"], r["tco_5yr_usd"], r["name"]))
    return rows


def build_tco_table(products: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for p in products:
        rows.append(
            {
                "id": p["id"],
                "name": p["name"],
                "benchmark_tier": p["benchmark_tier"],
                "upfront_usd": float(p["upfront_usd"]),
                "tco_1yr_usd": calc_tco(p, 1),
                "tco_3yr_usd": calc_tco(p, 3),
                "tco_5yr_usd": calc_tco(p, 5),
                "tco_5yr_with_optional_renewal_usd": calc_tco(p, 5, include_optional_renewal=True),
                "renewal_required": bool(p.get("renewal_required_to_keep_access", False)),
            }
        )
    rows.sort(key=lambda r: (r["tco_5yr_usd"], r["upfront_usd"], r["name"]))
    return rows


def format_markdown(tco_rows: list[dict[str, Any]], scenario_results: dict[str, list[dict[str, Any]]]) -> str:
    lines = [
        "## 1-Year, 3-Year, and 5-Year Total Cost of Ownership (USD)",
        "",
        "| Product | Benchmark Tier | Year 1 | Year 3 | Year 5 | Year 5 (w/ Optional Renewal) | Renewal Required? |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in tco_rows:
        req = "Yes" if r["renewal_required"] else "No"
        lines.append(
            f"| {r['name']} | {r['benchmark_tier']} | ${r['tco_1yr_usd']:.2f} | "
            f"${r['tco_3yr_usd']:.2f} | ${r['tco_5yr_usd']:.2f} | "
            f"${r['tco_5yr_with_optional_renewal_usd']:.2f} | {req} |"
        )
    lines.append("")
    lines.append("## Buyer-Scenario Fit Winners (Transparent Weighted Model)")
    lines.append("")
    lines.append("| Buyer Scenario | Top Match | Score | Runner-Up | Score |")
    lines.append("| --- | --- | ---: | --- | ---: |")
    for key, ranked in scenario_results.items():
        top = ranked[0]
        second = ranked[1]
        lines.append(
            f"| {SCENARIOS[key]['label']} | {top['name']} | {top['score']:.2f} | "
            f"{second['name']} | {second['score']:.2f} |"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Estate organizer kit TCO & scenario-fit benchmark")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Path to estate_organizers_2026.json")
    parser.add_argument(
        "--profile",
        choices=sorted(SCENARIOS.keys()),
        help="Run a single buyer scenario instead of all scenarios",
    )
    parser.add_argument("--all", action="store_true", help="Run all buyer scenarios (default)")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Output format")
    args = parser.parse_args()

    dataset = load_dataset(args.data)
    products = dataset["products"]
    tco_rows = build_tco_table(products)

    profiles = [args.profile] if args.profile else list(SCENARIOS.keys())
    scenario_results = {k: rank_scenario(products, k) for k in profiles}

    if args.format == "json":
        print(
            json.dumps(
                {
                    "verified_date": dataset["verified_date"],
                    "tco": tco_rows,
                    "scenarios": scenario_results,
                },
                indent=2,
            )
        )
    else:
        print(format_markdown(tco_rows, scenario_results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
