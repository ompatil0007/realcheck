"""
RealCheck core (working name) — Lesson: evidence before opinions.

Production rule #1 for a trust product: the score is computed by CODE
from an evidence ledger, never invented by an LLM. Agents collect
evidence; this module judges it. Every point in the score can be
traced back to a source, a timestamp and a raw extract.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

# Category weights (total 100). Official records matter most.
CATEGORY_WEIGHTS = {
    "official_records": 30,   # RERA, approvals, OC/CC
    "builder_broker_record": 20,
    "listing_consistency": 15,  # cross-portal price/area/photo match
    "price_sanity": 15,         # vs transaction comparables / anomaly model
    "documents": 10,
    "geo_project_health": 10,
}


@dataclass
class Evidence:
    category: str
    claim: str                 # what was found, in plain words
    source: str                # URL or document name
    polarity: int              # +1 supports trust, -1 red flag, 0 neutral
    strength: float            # 0..1 how strong this evidence is
    confidence: float          # 0..1 how sure we are of the finding
    raw: str = ""              # raw extract, kept separate from summary
    collected_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def fingerprint(self) -> str:
        """Hash of claim+source+raw: tamper-evident ledger entry."""
        payload = f"{self.category}|{self.claim}|{self.source}|{self.raw}"
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


class EvidenceLedger:
    """Append-only. Contradictions are preserved, never overwritten."""

    def __init__(self):
        self.entries: list[Evidence] = []

    def add(self, evidence: Evidence) -> Evidence:
        if evidence.category not in CATEGORY_WEIGHTS:
            raise ValueError(f"unknown category {evidence.category}")
        if evidence.polarity not in (-1, 0, 1):
            raise ValueError("polarity must be -1, 0 or +1")
        for name in ("strength", "confidence"):
            if not 0 <= getattr(evidence, name) <= 1:
                raise ValueError(f"{name} must be 0..1")
        self.entries.append(evidence)
        return evidence

    def by_category(self, category: str) -> list[Evidence]:
        return [e for e in self.entries if e.category == category]


def score_ledger(ledger: EvidenceLedger) -> dict:
    """
    Weighted trust score 0..100 + confidence + unknowns.
    Missing evidence lowers CONFIDENCE, and is listed as unknown —
    it is never silently treated as good or bad.
    """
    weighted, known_weight, unknowns, red_flags = 0.0, 0, [], []
    for category, weight in CATEGORY_WEIGHTS.items():
        entries = ledger.by_category(category)
        if not entries:
            unknowns.append(category)
            continue
        known_weight += weight
        # Category score: start neutral 50, move by evidence.
        delta = sum(e.polarity * e.strength * e.confidence for e in entries)
        cat_score = max(0.0, min(100.0, 50 + 50 * delta))
        weighted += cat_score * weight
        red_flags += [e.claim for e in entries if e.polarity == -1 and e.strength >= 0.7]

    score = round(weighted / known_weight) if known_weight else 0
    confidence = round(known_weight / 100, 2)

    if red_flags and score >= 70:
        verdict = "visit_with_checks"  # strong red flag caps enthusiasm
    elif score >= 75 and confidence >= 0.7:
        verdict = "proceed_to_legal_verification"
    elif score >= 55:
        verdict = "visit_with_checks"
    elif score >= 35:
        verdict = "high_risk"
    else:
        verdict = "avoid"

    return {
        "trust_score": score,
        "confidence": confidence,
        "verdict": verdict,
        "red_flags": red_flags,
        "unknowns": unknowns,
        "evidence_count": len(ledger.entries),
        "note": "Evidence-based decision support, not a legitimacy guarantee. "
                "Legal/title verification stays with a lawyer.",
    }


def forecast_price(today_price: float, years: int,
                   cagr_scenarios=(0.04, 0.06, 0.09)) -> dict:
    """
    Scenario range, never one number. The CAGR inputs will later come
    from Om's trained model; the maths here is deterministic code.
    """
    if years < 1 or years > 10:
        raise ValueError("horizon must be 1..10 years")
    labels = ("conservative", "base", "optimistic")
    return {
        "years": years,
        "today_price": today_price,
        "scenarios": {
            label: round(today_price * (1 + cagr) ** years)
            for label, cagr in zip(labels, cagr_scenarios)
        },
        "note": "Scenario estimate, not investment advice. "
                "Range widens with horizon; check backtest error.",
    }


def demo_report() -> dict:
    """Fictional sample listing, to prove the pipeline end to end."""
    ledger = EvidenceLedger()
    ledger.add(Evidence("official_records", "RERA registration matches project name",
                        "maharera.maharashtra.gov.in (sample)", +1, 0.9, 0.95))
    ledger.add(Evidence("official_records", "Possession delayed 8 months vs RERA date",
                        "maharera.maharashtra.gov.in (sample)", -1, 0.6, 0.9))
    ledger.add(Evidence("builder_broker_record", "Builder delivered 3 past projects",
                        "builder website + news (sample)", +1, 0.7, 0.8))
    ledger.add(Evidence("listing_consistency", "Price differs 12% across two portals",
                        "portal A vs portal B (sample)", -1, 0.8, 0.9))
    ledger.add(Evidence("price_sanity", "Price within normal range for micro-market",
                        "transaction comparables (sample)", +1, 0.7, 0.75))
    report = score_ledger(ledger)
    report["forecast_5y"] = forecast_price(8_000_000, 5)
    report["evidence"] = [
        {**asdict(e), "fingerprint": e.fingerprint} for e in ledger.entries
    ]
    return report


if __name__ == "__main__":
    print(json.dumps(demo_report(), indent=2))
