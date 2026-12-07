#!/usr/bin/env python3
"""
Offline 10-Section Family Estate Binder Readiness Audit CLI.

Helps a household score what an executor or surviving spouse could locate
today without guessing, and prints a prioritized gap checklist. Nothing is
sent over the network; all checks run locally.

Usage:
    python3 scripts/readiness_audit.py --sample
    python3 scripts/readiness_audit.py --input my_household.json
    python3 scripts/readiness_audit.py --emit-template > my_household.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SECTIONS: list[dict[str, Any]] = [
    {
        "id": "first_48h_contacts",
        "title": "Immediate 48-Hour Emergency Contacts",
        "urgency": "Hour 1",
        "weight": 12,
        "prompt": "Spouse/executor, estate attorney, CPA, employer HR, and primary physician listed in one call sheet",
    },
    {
        "id": "legal_document_locations",
        "title": "Signed Legal Documents Locator",
        "urgency": "Hour 1",
        "weight": 15,
        "prompt": "Physical locations of signed Will, Trust, Durable Financial POA, Healthcare Proxy, deeds, and vital records",
    },
    {
        "id": "dependents_and_pets",
        "title": "Dependents, Minor Children & Pet Care Directives",
        "urgency": "Hour 1",
        "weight": 10,
        "prompt": "Emergency short-term caregiver instructions, pediatrician/vet contacts, medications, and guardianship pointer",
    },
    {
        "id": "funeral_wishes",
        "title": "Funeral, Memorial & Final Wishes",
        "urgency": "Day 1",
        "weight": 8,
        "prompt": "Burial/cremation preferences, pre-paid funeral contract pointer, obituary notes, and contacts to notify",
    },
    {
        "id": "bank_and_cash_accounts",
        "title": "Bank, Cash & Safe Deposit Directory",
        "urgency": "Week 1",
        "weight": 12,
        "prompt": "Checking/savings institutions, last 4 digits, ownership type (individual/joint/POD), and safe deposit box key location",
    },
    {
        "id": "insurance_and_beneficiaries",
        "title": "Insurance Policies & Beneficiary Verification",
        "urgency": "Week 1",
        "weight": 12,
        "prompt": "Term/whole life, employer group life, health, home, auto, and umbrella policies with verified beneficiary dates",
    },
    {
        "id": "recurring_bills_autopay",
        "title": "Recurring Monthly Bills & Auto-Pay Map",
        "urgency": "Week 1",
        "weight": 10,
        "prompt": "Mortgage/rent, property tax, utilities, credit card autopay sources, and subscriptions to cancel quickly",
    },
    {
        "id": "digital_legacy_pointers",
        "title": "Digital Legacy & Password Vault Pointer (No Plaintext Passwords)",
        "urgency": "Week 1",
        "weight": 10,
        "prompt": "Password manager emergency kit location, Apple/Google Legacy Contact, primary email recovery, and hardware wallet pointer",
    },
    {
        "id": "investments_and_property",
        "title": "Retirement, Brokerage, Property & Vehicle Records",
        "urgency": "Week 2",
        "weight": 6,
        "prompt": "401(k)/IRA/brokerage custodians, TOD designations, mortgage servicer, property deeds, and vehicle titles",
    },
    {
        "id": "backup_321_handoff",
        "title": "3-2-1 Safe Storage & Executor Handoff Test",
        "urgency": "Ongoing",
        "weight": 5,
        "prompt": "Printed copy in fireproof safe + encrypted local digital copy + executor knows exact location and how to open it",
    },
]

SAMPLE_HOUSEHOLD: dict[str, bool] = {
    "first_48h_contacts": True,
    "legal_document_locations": True,
    "dependents_and_pets": False,
    "funeral_wishes": False,
    "bank_and_cash_accounts": True,
    "insurance_and_beneficiaries": False,
    "recurring_bills_autopay": False,
    "digital_legacy_pointers": False,
    "investments_and_property": True,
    "backup_321_handoff": False,
}


def evaluate_readiness(answers: dict[str, bool]) -> dict[str, Any]:
    total_weight = sum(s["weight"] for s in SECTIONS)
    earned = 0
    completed = []
    missing = []

    for section in SECTIONS:
        sid = section["id"]
        is_done = bool(answers.get(sid, False))
        entry = {
            "id": sid,
            "title": section["title"],
            "urgency": section["urgency"],
            "weight": section["weight"],
            "prompt": section["prompt"],
        }
        if is_done:
            earned += section["weight"]
            completed.append(entry)
        else:
            missing.append(entry)

    pct = round((earned / total_weight) * 100, 1) if total_weight else 0.0
    if pct >= 85:
        band = "Ready for annual review"
    elif pct >= 55:
        band = "Partial coverage (high-risk gaps remain)"
    else:
        band = "High executor risk (missing critical Hour-1 or Week-1 records)"

    urgency_order = {"Hour 1": 1, "Day 1": 2, "Week 1": 3, "Week 2": 4, "Ongoing": 5}
    missing.sort(key=lambda item: (urgency_order.get(item["urgency"], 9), -item["weight"]))

    return {
        "score_points": earned,
        "max_points": total_weight,
        "readiness_pct": pct,
        "band": band,
        "completed_count": len(completed),
        "missing_count": len(missing),
        "completed": completed,
        "missing_prioritized": missing,
    }


def render_report(result: dict[str, Any]) -> str:
    lines = [
        f"Estate Binder Readiness Score: {result['score_points']}/{result['max_points']} ({result['readiness_pct']}%)",
        f"Status: {result['band']}",
        f"Sections complete: {result['completed_count']} / {result['completed_count'] + result['missing_count']}",
        "",
    ]
    if result["missing_prioritized"]:
        lines.append("Prioritized Missing Sections (Fix in Order):")
        for idx, item in enumerate(result["missing_prioritized"], start=1):
            lines.append(
                f"  {idx}. [{item['urgency']}] {item['title']} (+{item['weight']} pts): {item['prompt']}"
            )
    else:
        lines.append("All 10 core estate binder sections are documented. Schedule a 15-minute annual review.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline 10-section estate binder readiness audit")
    parser.add_argument("--sample", action="store_true", help="Run against a built-in example household")
    parser.add_argument("--input", type=Path, help="Path to JSON file mapping section IDs to true/false")
    parser.add_argument("--emit-template", action="store_true", help="Print a blank JSON template to stdout")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    args = parser.parse_args()

    if args.emit_template:
        template = {s["id"]: False for s in SECTIONS}
        print(json.dumps(template, indent=2))
        return 0

    if args.input:
        with args.input.open("r", encoding="utf-8") as fh:
            answers = json.load(fh)
    elif args.sample:
        answers = SAMPLE_HOUSEHOLD
    else:
        parser.error("Provide --sample, --input <file.json>, or --emit-template")

    result = evaluate_readiness(answers)
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(render_report(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
