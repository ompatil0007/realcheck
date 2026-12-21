"""Phase 1-2: supervisor deep agent + parallel verification team + critic.
Agents collect evidence into the ledger; judge maths stays in core.py.
External facts come through tools.py interfaces (sample adapters labelled).
A listing may carry a `demo` dict in demo data simulating tool findings —
always labelled sample in evidence sources."""
from concurrent.futures import ThreadPoolExecutor
from core import Evidence, EvidenceLedger, score_ledger, forecast_price
from intake import intake_text
from tools import WebSearchTool, MahaRERATool, GeoTool, hash_distance

PLAN = ["intake: extract structured facts",
        "official-record agent: MahaRERA match",
        "investigator agent: builder/broker record",
        "cross-check agent: portal consistency + photo reuse",
        "price analyst: anomaly vs comparables",
        "geo agent: micro-market facts",
        "document agent: checklist status",
        "critic: attack the listing, find gaps",
        "judge: score from evidence ledger"]

def _ev(ledger, cat, claim, source, pol, strength, conf, raw=""):
    ledger.add(Evidence(cat, claim, source, pol, strength, conf, raw=raw))

def agent_official(listing, demo, ledger):
    tool = MahaRERATool()
    res = tool.lookup(listing.get("rera_number"), demo.get("rera_record"))
    if not listing.get("rera_number"):
        _ev(ledger, "official_records", "No RERA number in listing — cannot verify registration",
            "intake", -1, 0.7, 1.0)
    elif res.data["found"]:
        rec = res.data["record"]
        _ev(ledger, "official_records",
            f"RERA record found: {rec.get('project','project')} by {rec.get('promoter','promoter')}",
            "maharera(sample)", +1, 0.9, 0.9, raw=str(rec))
        if rec.get("delay_months", 0) > 0:
            _ev(ledger, "official_records",
                f"Possession delayed {rec['delay_months']} months vs RERA date",
                "maharera(sample)", -1, 0.6, 0.9)
        if rec.get("oc") is False:
            _ev(ledger, "official_records", "Occupancy certificate not on record",
                "maharera(sample)", -1, 0.8, 0.85)
    else:
        _ev(ledger, "official_records",
            "RERA number given but no matching record found (sample lookup)",
            "maharera(sample)", -1, 0.9, 0.8)

def agent_investigator(listing, demo, ledger):
    hits = WebSearchTool().search("builder broker record", demo.get("web_hits")).data["hits"]
    if not hits:
        return  # unknown stays unknown -> lower confidence, listed by judge
    for h in hits:
        _ev(ledger, "builder_broker_record", h["claim"], h.get("source", "web(sample)"),
            h.get("polarity", 0), h.get("strength", 0.5), h.get("confidence", 0.7),
            raw=h.get("raw", ""))

def agent_crosscheck(listing, demo, ledger):
    portals = demo.get("portal_prices") or []
    if listing.get("price_inr") and len(portals) >= 2:
        spread = (max(portals) - min(portals)) / max(portals)
        if spread > 0.08:
            _ev(ledger, "listing_consistency",
                f"Price differs {spread:.0%} across portals", "cross-portal(sample)",
                -1, 0.8, 0.9, raw=str(portals))
        else:
            _ev(ledger, "listing_consistency", "Price consistent across portals",
                "cross-portal(sample)", +1, 0.6, 0.85, raw=str(portals))
    photos = demo.get("photo_phashes") or []
    for i in range(len(photos)):
        for j in range(i + 1, len(photos)):
            if hash_distance(photos[i], photos[j]) <= 4:
                _ev(ledger, "listing_consistency",
                    "Same photo reused across different listings (pHash match)",
                    "photo-forensics", -1, 0.85, 0.9)
                return
    if demo.get("phone_reuse_count", 0) >= 5:
        _ev(ledger, "listing_consistency",
            f"Same phone on {demo['phone_reuse_count']} listings (possible bait listings)",
            "cross-portal(sample)", -1, 0.6, 0.75)

def agent_price(listing, demo, ledger):
    """Uses ml price model if provided in demo['price_assessment'], else
    comparables median from demo. Numbers from code/models, never LLM."""
    a = demo.get("price_assessment")
    if a:
        pol = -1 if a["anomaly"] else +1
        _ev(ledger, "price_sanity", a["claim"], "price-model(synthetic-trained)",
            pol, 0.75, a.get("confidence", 0.7), raw=str(a))
    elif demo.get("comparable_ppsf") and listing.get("price_inr") and listing.get("area_sqft"):
        ppsf = listing["price_inr"] / listing["area_sqft"]
        ratio = ppsf / demo["comparable_ppsf"]
        if ratio < 0.75:
            _ev(ledger, "price_sanity",
                f"Price {ratio:.0%} of comparable rate — too good, verify carefully",
                "comparables(sample)", -1, 0.8, 0.8)
        elif ratio > 1.25:
            _ev(ledger, "price_sanity", f"Price {ratio:.0%} of comparable rate — overpriced",
                "comparables(sample)", -1, 0.5, 0.8)
        else:
            _ev(ledger, "price_sanity", "Price within normal range vs comparables",
                "comparables(sample)", +1, 0.7, 0.8)

def agent_geo(area, demo, ledger):
    facts = GeoTool().area_facts(area).data
    if "unknown_area" in facts:
        return
    score = (facts["schools_3km"] + facts["hospitals_3km"]
             - facts["metro_km"] - (3 if facts["flood_risk"] != "low" else 0))
    _ev(ledger, "geo_project_health",
        f"{area}: metro {facts['metro_km']}km, schools {facts['schools_3km']}, "
        f"hospitals {facts['hospitals_3km']}, flood risk {facts['flood_risk']}",
        "geo(sample)", +1 if score > 4 else -1, 0.5, 0.7, raw=str(facts))

def agent_documents(demo, ledger):
    docs = demo.get("documents_seen")
    if docs is None:
        return
    missing = [d for d in ("title", "oc", "cc", "share_certificate") if d not in docs]
    if missing:
        _ev(ledger, "documents", f"Documents not yet seen: {', '.join(missing)}",
            "document-checklist", -1, 0.5, 0.9)
    else:
        _ev(ledger, "documents", "Core documents seen (title/OC/CC/share certificate)",
            "document-checklist", +1, 0.8, 0.9)

def critic(ledger, report):
    """Red-team: list attacks/gaps the judge must not ignore."""
    attacks = []
    cats = {e.category for e in ledger.entries}
    for cat in report["unknowns"]:
        attacks.append(f"No evidence for {cat} — verdict must stay provisional")
    neg = [e for e in ledger.entries if e.polarity == -1]
    pos = [e for e in ledger.entries if e.polarity == +1]
    if neg and pos:
        attacks.append("Evidence conflicts: positives and red flags both present — "
                       "read both before deciding")
    if report["confidence"] < 0.7:
        attacks.append(f"Confidence only {report['confidence']} — do not pay any token yet")
    return attacks

def fraud_graph(listings):
    """Entity graph: shared phone/photo/builder across listings."""
    from collections import defaultdict
    by_phone, by_builder = defaultdict(list), defaultdict(list)
    for i, l in enumerate(listings):
        if l.get("phone"): by_phone[l["phone"]].append(i)
        if l.get("builder"): by_builder[l["builder"]].append(i)
    flags = []
    for phone, idx in by_phone.items():
        if len(idx) >= 3:
            flags.append({"entity": f"phone {phone}", "listings": idx,
                          "flag": "phone reused across many listings"})
    return {"shared_phones": {k: v for k, v in by_phone.items() if len(v) > 1},
            "shared_builders": {k: v for k, v in by_builder.items() if len(v) > 1},
            "flags": flags}

def regulatory_audit(ad_claims: dict, rera_record: dict) -> dict:
    """Phase 2: ad vs RERA disclosure diff (timestamped evidence)."""
    from datetime import datetime, timezone
    diffs = []
    for field in ("price_inr", "carpet_area_sqft", "possession_date", "rera_number"):
        if field in ad_claims and field in rera_record and ad_claims[field] != rera_record[field]:
            diffs.append({"field": field, "ad": ad_claims[field], "rera": rera_record[field]})
    return {"checked_at": datetime.now(timezone.utc).isoformat(),
            "diffs": diffs, "clean": not diffs,
            "note": "Sample comparison; live audit needs lawful ad/RERA data feeds."}

def investigate(text, demo=None, forecast_years=5, parallel=True):
    """Supervisor: plan -> parallel fan-out -> critic -> judge report."""
    demo = demo or {}
    intake = intake_text(text)
    listing, area = intake["listing"], intake["area"]
    ledger = EvidenceLedger()
    jobs = [(agent_official, (listing, demo, ledger)),
            (agent_investigator, (listing, demo, ledger)),
            (agent_crosscheck, (listing, demo, ledger)),
            (agent_price, (listing, demo, ledger)),
            (agent_geo, (area, demo, ledger)),
            (agent_documents, (demo, ledger))]
    if parallel:
        # Each agent writes to its own ledger then merge (thread-safe, isolated context)
        ledgers = [EvidenceLedger() for _ in jobs]
        def run(job, led):
            fn, args = job
            fn(*[led if a is ledger else a for a in args])
        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(lambda jl: run(jl[0], jl[1]), zip(jobs, ledgers)))
        for led in ledgers:
            ledger.entries.extend(led.entries)
    else:
        for fn, args in jobs: fn(*args)
    report = score_ledger(ledger)
    report.update({
        "plan": PLAN, "intake": intake, "area": area,
        "critic_attacks": critic(ledger, report),
        "evidence": [{**e.__dict__, "fingerprint": e.fingerprint} for e in ledger.entries],
        "contradictions": [e.claim for e in ledger.entries if e.polarity == -1],
        "sample_data": bool(demo),
        "next_checks": _next_checks(report, intake),
    })
    if listing.get("price_inr"):
        report["forecast"] = forecast_price(listing["price_inr"], forecast_years)
    return report

def _next_checks(report, intake):
    checks = []
    if "rera_number" in intake["missing_fields"]:
        checks.append("Ask broker for MahaRERA registration number")
    if "official_records" in report["unknowns"] or report["red_flags"]:
        checks.append("Verify RERA record and OC/CC before any token payment")
    checks.append("Site visit with checklist; verify who payment goes to")
    checks.append("Lawyer title verification before agreement")
    return checks
