#!/usr/bin/env python3
"""
Audit dealer homepage domains against dealer names to spot likely mismatches.

Usage:
    python3 backend/scripts/audit_homepage_domains.py [--limit N]

Outputs a summary of dealers whose `homepage_url` domain does not share enough
tokens with the dealer name (after normalisation) or who appear to share the
exact same domain with another dealer.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

from app.core.database import SessionLocal  # noqa: E402
from app.models import Dealer  # noqa: E402


# Words that commonly appear in dealer names but add no signal for domains.
STOP_WORDS = {
    "toyota",
    "inc",
    "llc",
    "co",
    "company",
    "motors",
    "auto",
    "automotive",
    "dealer",
    "group",
    "sales",
    "and",
    "&",
    "the",
    "of",
}

# Known brand/group aliases where the domain may differ substantially.
APPROVED_ALIASES: Dict[str, List[str]] = {
    "autonation": ["autonation"],
    "fredhaas": ["fredhaas"],
    "jeffwyler": ["jeffwyler"],
    "andymohr": ["andymohr"],
    "billestes": ["billestes"],
    "lithia": ["lithia", "driveyourmarket"],
    "carter": ["carter"],
    "mungenast": ["mungenast"],
    "umsansky": ["umansky"],
    "penske": ["penske"],
    "mountainstates": ["mountainstates", "msidealer"],
    "teamtoyota": ["teamtoyota", "team-toyota"],
}


def normalise_name(name: str) -> List[str]:
    """Break dealer name into filtered tokens."""
    tokens: List[str] = []
    for raw in name.lower().replace("/", " ").replace("-", " ").split():
        cleaned = "".join(ch for ch in raw if ch.isalnum())
        if not cleaned or cleaned in STOP_WORDS:
            continue
        tokens.append(cleaned)
    return tokens


def extract_domain(url: str) -> str:
    """Return netloc without scheme/port; fallback to raw host on parse failure."""
    parsed = urlparse(url or "")
    if parsed.netloc:
        host = parsed.netloc
    else:
        host = url
    return host.lower().split(":")[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit dealer homepage domains.")
    parser.add_argument("--limit", type=int, default=None, help="Max dealers to check (debug).")
    parser.add_argument("--min-match", type=int, default=1, help="Minimum name tokens that must appear in domain.")
    args = parser.parse_args()

    session = SessionLocal()
    try:
        query = session.query(Dealer).order_by(Dealer.code)
        if args.limit:
            query = query.limit(args.limit)
        dealers: List[Dealer] = query.all()
    finally:
        session.close()

    domain_map: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    suspect_mismatches: List[Tuple[Dealer, str, List[str]]] = []

    for dealer in dealers:
        homepage = dealer.homepage_url or ""
        if not homepage:
            suspect_mismatches.append((dealer, "", []))
            continue

        domain = extract_domain(homepage)
        domain_map[domain].append((dealer.code, dealer.name))

        tokens = normalise_name(dealer.name or "")
        if not tokens:
            continue

        matches = sum(1 for token in tokens if token and token in domain)
        approved = any(alias in domain for alias_list in APPROVED_ALIASES.values() for alias in alias_list)

        if matches < args.min_match and not approved:
            suspect_mismatches.append((dealer, domain, tokens))

    print("=== Suspect Domain Matches ===")
    if not suspect_mismatches:
        print("All dealer domains matched expected name tokens (within alias rules).")
    else:
        for dealer, domain, tokens in suspect_mismatches:
            print(
                f"- {dealer.code} {dealer.name}: domain='{domain}' "
                f"tokens={tokens} homepage='{dealer.homepage_url}'"
            )

    print("\n=== Shared Domains ===")
    shared = {dom: entries for dom, entries in domain_map.items() if len(entries) > 1}
    if not shared:
        print("No shared domains detected.")
    else:
        for domain, entries in shared.items():
            print(f"- {domain}: {entries}")


if __name__ == "__main__":
    main()
