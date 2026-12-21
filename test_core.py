from core import Evidence, EvidenceLedger, forecast_price, score_ledger, demo_report

def test_empty_ledger_is_unknown_not_trusted():
    r = score_ledger(EvidenceLedger())
    assert r["trust_score"] == 0 and r["confidence"] == 0 and len(r["unknowns"]) == 6

def test_positive_evidence_raises_score():
    led = EvidenceLedger()
    led.add(Evidence("official_records", "RERA matches", "src", +1, 1.0, 1.0))
    r = score_ledger(led)
    assert r["trust_score"] == 100 and r["confidence"] == 0.3

def test_strong_red_flag_is_reported_and_caps_verdict():
    led = EvidenceLedger()
    for cat in ("official_records", "builder_broker_record", "listing_consistency",
                "price_sanity", "documents", "geo_project_health"):
        led.add(Evidence(cat, "good", "src", +1, 1.0, 1.0))
    led.add(Evidence("documents", "OC missing", "src", -1, 0.9, 1.0))
    r = score_ledger(led)
    assert "OC missing" in r["red_flags"]
    assert r["verdict"] == "visit_with_checks"

def test_invalid_evidence_rejected():
    led = EvidenceLedger()
    try:
        led.add(Evidence("nonsense", "x", "src", +1, 0.5, 0.5))
        raise AssertionError("should reject unknown category")
    except ValueError:
        pass

def test_forecast_is_a_range_and_validates_horizon():
    f = forecast_price(8_000_000, 5)
    s = f["scenarios"]
    assert s["conservative"] < s["base"] < s["optimistic"]
    try:
        forecast_price(8_000_000, 11)
        raise AssertionError("should reject >10 years")
    except ValueError:
        pass

def test_demo_report_end_to_end():
    r = demo_report()
    assert 0 <= r["trust_score"] <= 100
    assert r["evidence_count"] == 5
    assert all("fingerprint" in e for e in r["evidence"])

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print(f"PASS {name}")
    print("All RealCheck core tests passed.")
