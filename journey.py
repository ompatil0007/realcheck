"""Phase 4: buyer journey + deep-agent harness. Deterministic money maths;
drafts only for negotiation; lawyer gate for documents/legal."""
import json, math, os
from collections import Counter

# --- matching with rejection memory ---
class BuyerMemory:
    def __init__(self, prefs=None):
        self.prefs = prefs or {"areas": [], "max_price": None, "min_bhk": 1}
        self.rejected = {}   # listing_id -> reason
        self.liked = []
        self.alerts = []
    def reject(self, listing_id, reason): self.rejected[listing_id] = reason
    def like(self, listing_id): self.liked.append(listing_id)
    def match(self, listings):
        out = []
        for l in listings:
            if l["id"] in self.rejected: continue
            score, reasons = 0, []
            if self.prefs["areas"] and l.get("area") in self.prefs["areas"]:
                score += 3; reasons.append("preferred area")
            if self.prefs["max_price"] and l.get("price_inr", 10**12) <= self.prefs["max_price"]:
                score += 3; reasons.append("within budget")
            if l.get("bhk", 0) >= self.prefs["min_bhk"]:
                score += 2; reasons.append("size fits")
            if l.get("trust_score", 0) >= 70:
                score += 2; reasons.append("high trust score")
            out.append({**l, "match_score": score, "match_reasons": reasons})
        return sorted(out, key=lambda x: -x["match_score"])
    def price_drop_alerts(self, old, new):
        alerts = []
        for lid, price in new.items():
            if lid in old and price < old[lid] and lid not in self.rejected:
                alerts.append({"listing_id": lid, "old": old[lid], "new": price,
                               "drop_pct": round((old[lid]-price)/old[lid], 3)})
        self.alerts.extend(alerts); return alerts

def compare(listings):
    keys = ["area", "bhk", "sqft", "price_inr", "trust_score"]
    return {"columns": [l["id"] for l in listings],
            "rows": {k: [l.get(k) for l in listings] for k in keys},
            "ppsf": [round(l["price_inr"]/l["sqft"]) if l.get("sqft") else None
                     for l in listings]}

# --- visit ---
def visit_plan(listing, when):
    return {"listing_id": listing.get("id"), "when": when,
            "checklist": ["Match flat/project with listing photos",
                          "Check RERA board at site", "Water/power/lift reality",
                          "Neighbourhood at peak hour", "Broker ID + RERA agent reg",
                          "Exact carpet area measurement", "Society/maintenance charges"],
            "reminder": f"Site visit {when} — carry checklist, pay no token on spot",
            "status": "planned (human confirms booking)"}

def visit_debrief(memory, listing_id, notes, liked):
    if liked: memory.like(listing_id)
    else: memory.reject(listing_id, notes)
    return {"listing_id": listing_id, "liked": liked, "notes": notes,
            "memory_updated": True}

# --- negotiation coach: drafts only, human sends ---
def negotiation_draft(listing, fair_price, buyer_name="Buyer"):
    offer = int(fair_price * 0.96)
    return {"suggested_offer_inr": offer,
            "strategy": ["Anchor on comparable evidence, not emotion",
                         "Ask what is included: parking, club, maintenance",
                         "Keep token refundable in writing until documents verified"],
            "draft_message": (f"Hello, I visited the {listing.get('bhk','')}BHK in "
                              f"{listing.get('area','')}. Based on comparable prices, "
                              f"I can offer ₹{offer:,} subject to document verification. "
                              f"Please confirm total cost breakup. — {buyer_name}"),
            "human_sends": True}

# --- loan / total cost: deterministic ---
def emi(principal, annual_rate_pct, years):
    r = annual_rate_pct / 1200; n = years * 12
    e = principal * r * (1+r)**n / ((1+r)**n - 1)
    return {"emi_inr": round(e), "total_paid_inr": round(e*n),
            "total_interest_inr": round(e*n - principal),
            "note": "Estimate only; bank sanction decides. Not financial advice."}

def total_cost(price_inr, stamp_pct=6.0, reg_pct=1.0, gst_pct=0.0, maintenance_yr=0):
    stamp = price_inr*stamp_pct/100; reg = price_inr*reg_pct/100; gst = price_inr*gst_pct/100
    return {"price_inr": price_inr, "stamp_duty_inr": round(stamp),
            "registration_inr": round(reg), "gst_inr": round(gst),
            "maintenance_first_year_inr": maintenance_yr,
            "all_in_inr": round(price_inr+stamp+reg+gst+maintenance_yr),
            "note": "Rates are configurable defaults; verify current Maharashtra rates."}

def loan_eligibility(monthly_income, existing_emi=0, foir=0.5):
    max_emi = max(0, monthly_income*foir - existing_emi)
    return {"max_emi_inr": round(max_emi),
            "documents": ["PAN", "Aadhaar", "salary slips 3m", "bank statements 6m",
                          "ITR/Form 16", "property documents"],
            "note": "Rough FOIR estimate, not a sanction."}

# --- document RAG: TF-IDF retrieval + red-flag rules, lawyer gate ---
RED_FLAG_PATTERNS = {
    "non-refundable token": "Non-refundable token before verification — money-safety risk",
    "cash": "Cash payment mentioned — insist on traceable payment + receipt",
    "power of attorney": "PoA sale — lawyer must verify authority chain",
    "no oc": "No occupancy certificate — possession/legal risk",
    "unregistered": "Unregistered agreement — enforceability risk",
    "penalty": "Penalty clause — check one-sided terms",
}
class DocumentRAG:
    def __init__(self): self.chunks = []
    def add(self, name, text):
        for i, para in enumerate([p for p in text.split("\n") if p.strip()]):
            self.chunks.append({"doc": name, "chunk": i, "text": para})
    def ask(self, question, top=3):
        q = Counter(question.lower().split())
        scored = []
        for c in self.chunks:
            words = Counter(c["text"].lower().split())
            score = sum(min(q[w], words[w]) for w in q)
            if score: scored.append((score, c))
        hits = [c for _, c in sorted(scored, key=lambda x: -x[0])[:top]]
        return {"question": question, "citations": hits,
                "answer_basis": "retrieved text only; LLM summarises when key configured",
                "lawyer_gate": "Legal conclusions require a human lawyer."}
    def red_flags(self):
        flags = []
        for c in self.chunks:
            low = c["text"].lower()
            for pat, msg in RED_FLAG_PATTERNS.items():
                if pat in low:
                    flags.append({"flag": msg, "doc": c["doc"], "excerpt": c["text"][:160]})
        return flags

def closing_checklist():
    return ["Verify title chain + encumbrance (lawyer)", "RERA + OC/CC verified",
            "Agreement registered", "Payment only to verified payee, traceable",
            "Stamp duty + registration paid", "Society NOC / share certificate transfer",
            "Possession letter + keys + meter readings", "Maintenance/society transfer",
            "Keep evidence bundle (all receipts + documents)"]

def underwriting(price_inr, monthly_rent, vacancy_pct=8, maintenance_yr=60000,
                 appreciation_pct=6, years=5):
    gross_yield = monthly_rent*12/price_inr
    net_annual = monthly_rent*12*(1-vacancy_pct/100) - maintenance_yr
    future = price_inr*(1+appreciation_pct/100)**years
    return {"gross_rental_yield_pct": round(gross_yield*100, 2),
            "net_annual_cashflow_inr": round(net_annual),
            "future_value_scenario_inr": round(future),
            "note": "Scenario maths, not investment advice; tax not included."}

# --- deep-agent harness: workspace, checkpoint/resume, HITL, monitoring ---
class DeepAgentRun:
    def __init__(self, run_id, workspace):
        self.run_id = run_id; self.workspace = workspace
        os.makedirs(workspace, exist_ok=True)
        self.state = {"run_id": run_id, "plan": [], "done": [], "pending_gate": None,
                      "context_summary": ""}
    def set_plan(self, steps): self.state["plan"] = list(steps)
    def complete_step(self, step, artifact=None):
        self.state["done"].append(step)
        if artifact:
            with open(os.path.join(self.workspace, f"{step}.json"), "w") as f:
                json.dump(artifact, f, default=str)
        self.checkpoint()
    def request_gate(self, action):
        self.state["pending_gate"] = {"action": action, "status": "awaiting_human"}
        self.checkpoint(); return self.state["pending_gate"]
    def resolve_gate(self, decision):  # approve / edit / reject
        assert decision in ("approve", "edit", "reject")
        gate = self.state["pending_gate"]; gate["status"] = decision
        self.state["pending_gate"] = None; self.checkpoint(); return gate
    def summarise_context(self, text, keep=280):
        self.state["context_summary"] = (self.state["context_summary"] + " " + text)[-keep:]
        return self.state["context_summary"]
    def checkpoint(self):
        path = os.path.join(self.workspace, "checkpoint.json")
        with open(path, "w") as f: json.dump(self.state, f)
        return path
    @classmethod
    def resume(cls, workspace):
        with open(os.path.join(workspace, "checkpoint.json")) as f:
            state = json.load(f)
        run = cls(state["run_id"], workspace); run.state = state; return run
    def remaining(self):
        return [s for s in self.state["plan"] if s not in self.state["done"]]

class MonitoringAgent:
    def __init__(self): self.watches = {}
    def watch(self, listing_id, snapshot): self.watches[listing_id] = snapshot
    def check(self, listing_id, new_snapshot):
        old = self.watches.get(listing_id, {}); changes = []
        for k, v in new_snapshot.items():
            if k in old and old[k] != v:
                changes.append({"field": k, "old": old[k], "new": v})
        self.watches[listing_id] = new_snapshot
        return {"listing_id": listing_id, "changes": changes,
                "alert": bool(changes)}
