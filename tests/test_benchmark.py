#!/usr/bin/env python3
"""Unit tests for dataset integrity, TCO math, scenario fairness, and anti-slop prose gates."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import readiness_audit  # noqa: E402
import tco_and_fit_benchmark as bench  # noqa: E402


BANNED_SLOP_WORDS = [
    "delve",
    "seamless",
    "seamlessly",
    "leverage",
    "game-changer",
    "game changer",
    "unlock",
    "elevate",
    "cutting-edge",
    "tapestry",
    "realm",
    "robust",
    "streamline",
    "unleash",
    "supercharge",
]


class TestEstateOrganizerBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dataset = bench.load_dataset()
        cls.products = cls.dataset["products"]
        cls.by_id = {p["id"]: p for p in cls.products}

    def test_dataset_has_required_fields_and_live_urls(self) -> None:
        self.assertGreaterEqual(len(self.products), 8)
        for p in self.products:
            for key in ("id", "name", "maker", "format", "upfront_usd", "url", "best_for", "key_limitation"):
                self.assertIn(key, p, f"Missing {key} on {p.get('id')}")
            self.assertTrue(p["url"].startswith("https://"), f"Non-HTTPS url on {p['id']}")
            self.assertEqual(p.get("verified_http"), 200)

    def test_tco_math_accuracy(self) -> None:
        # One-time kits have identical 1-year and 5-year TCO.
        lv = self.by_id["legacyvault-2027"]
        self.assertEqual(bench.calc_tco(lv, 1), 27.0)
        self.assertEqual(bench.calc_tco(lv, 5), 27.0)

        # Cloud subscription kits compound across years.
        everplans = self.by_id["everplans-premium"]
        self.assertEqual(bench.calc_tco(everplans, 1), 99.99)
        self.assertEqual(bench.calc_tco(everplans, 5), 499.95)

        trustworthy = self.by_id["trustworthy-silver"]
        self.assertEqual(bench.calc_tco(trustworthy, 5), 600.0)

        # WillMaker Plus optional renewal only counts when requested.
        willmaker = self.by_id["quicken-willmaker-plus"]
        self.assertEqual(bench.calc_tco(willmaker, 5, include_optional_renewal=False), 149.0)
        self.assertEqual(bench.calc_tco(willmaker, 5, include_optional_renewal=True), 308.96)

    def test_honest_scenario_winners_not_self_rigged(self) -> None:
        # Competitors MUST win the scenarios where they are objectively better suited.
        self.assertEqual(bench.rank_scenario(self.products, "need-legal-will")[0]["id"], "quicken-willmaker-plus")
        self.assertEqual(bench.rank_scenario(self.products, "physical-paper-originals")[0]["id"], "the-nokbox-original")
        self.assertEqual(bench.rank_scenario(self.products, "non-us-regional")[0]["id"], "the-kept-file-organizer")
        self.assertEqual(
            bench.rank_scenario(self.products, "pen-and-paper-gift")[0]["id"],
            "peter-pauper-im-dead-now-what",
        )
        self.assertEqual(
            bench.rank_scenario(self.products, "cloud-family-collaboration")[0]["id"],
            "everplans-premium",
        )
        self.assertEqual(
            bench.rank_scenario(self.products, "offline-fillable-spreadsheet")[0]["id"],
            "legacyvault-2027",
        )

    def test_readiness_audit_scoring(self) -> None:
        res = readiness_audit.evaluate_readiness(readiness_audit.SAMPLE_HOUSEHOLD)
        self.assertEqual(res["max_points"], 100)
        self.assertEqual(res["completed_count"], 4)
        self.assertEqual(res["missing_count"], 6)
        # Missing items must prioritize Hour 1 before Day 1 and Week 1.
        self.assertEqual(res["missing_prioritized"][0]["urgency"], "Hour 1")

        full = readiness_audit.evaluate_readiness({s["id"]: True for s in readiness_audit.SECTIONS})
        self.assertEqual(full["readiness_pct"], 100.0)
        self.assertEqual(full["missing_count"], 0)

    def test_readme_disclosure_and_zero_slop_gate(self) -> None:
        readme_path = REPO_ROOT / "README.md"
        self.assertTrue(readme_path.exists(), "README.md must exist")
        text = readme_path.read_text(encoding="utf-8")

        # 1. Explicit honest disclosure within the first 700 characters.
        self.assertIn("Disclosure: I built and run", text[:700])

        # 2. Zero em dashes or en dashes.
        self.assertNotIn("\u2014", text, "README must not contain em dashes")
        self.assertNotIn("\u2013", text, "README must not contain en dashes")

        # 3. Zero banned AI-slop hype words.
        lower = text.lower()
        for word in BANNED_SLOP_WORDS:
            self.assertIsNone(
                re.search(rf"\b{re.escape(word)}\b", lower),
                f"Banned AI-slop word found in README.md: {word}",
            )

        # 4. Contains key verified product links.
        for expected_url in (
            "https://www.willmaker.com/lander/pricing",
            "https://www.thenokbox.com/products/nokbox",
            "https://thekeptfile.gumroad.com/l/legacy-organizer",
            "https://benthepythondev.gumroad.com/l/azdvsl",
            "https://vault.heldandtold.com",
            "https://www.peterpauper.com/products/im-dead-now-what-organizer",
            "https://www.cleverfoxplanner.com/products/end-of-life-planner",
            "https://www.everplans.com/pricing",
            "https://www.trustworthy.com/pricing",
            "https://ohiostate.mylegacygift.org/personal-estate-planning-kit",
        ):
            self.assertIn(expected_url, text, f"Expected live verified URL missing: {expected_url}")


if __name__ == "__main__":
    unittest.main()
