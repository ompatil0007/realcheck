"""Phase 3: models Om trains. Dataset here is SYNTHETIC (labelled everywhere);
metrics are synthetic-data metrics, never real-world claims. Real lawful data
plugs into the same pipeline. numpy ridge/logistic — no sklearn dependency."""
import math, random
import numpy as np

AREAS = {"Hinjewadi": 9500, "Wakad": 10200, "Baner": 12500, "Kharadi": 9800,
         "Balewadi": 11000, "Hadapsar": 8200, "Kothrud": 13500, "Aundh": 12800}

def synthetic_listings(n=800, seed=42):
    """SYNTHETIC listings: ppsf ~ area base * config/age/metro effects + noise.
    ~6% planted anomalies (bait prices) labelled for anomaly training."""
    rng = random.Random(seed); rows = []
    for _ in range(n):
        area = rng.choice(list(AREAS)); bhk = rng.choice([1,2,2,3,3,4])
        sqft = int(bhk * rng.uniform(380, 520)); age = rng.randint(0, 15)
        metro_km = round(rng.uniform(0.3, 8), 1)
        ppsf = AREAS[area] * (1 + 0.03*(bhk-2)) * (1 - 0.008*age) * (1 - 0.015*metro_km)
        ppsf *= rng.gauss(1, 0.05)
        anomaly = rng.random() < 0.06
        if anomaly: ppsf *= rng.choice([0.55, 0.65, 1.45])
        rows.append({"area": area, "bhk": bhk, "sqft": sqft, "age": age,
                     "metro_km": metro_km, "ppsf": round(ppsf),
                     "price_inr": int(ppsf*sqft), "anomaly": int(anomaly),
                     "synthetic": True})
    return rows

def _features(rows):
    areas = sorted(AREAS)
    X = []
    for r in rows:
        X.append([1, r["bhk"], r["sqft"]/1000, r["age"], r["metro_km"]]
                 + [1 if r["area"] == a else 0 for a in areas])
    return np.array(X, float)

class RidgeModel:
    def __init__(self, lam=1.0): self.lam = lam
    def fit(self, X, y):
        A = X.T@X + self.lam*np.eye(X.shape[1]); A[0,0] -= self.lam
        self.w = np.linalg.solve(A, X.T@y); return self
    def predict(self, X): return X@self.w

def train_price_model(rows=None):
    rows = rows or synthetic_listings()
    clean = [r for r in rows if not r["anomaly"]]
    cut = int(len(clean)*0.8); tr, te = clean[:cut], clean[cut:]
    model = RidgeModel().fit(_features(tr), np.log([r["ppsf"] for r in tr]))
    pred = np.exp(model.predict(_features(te))); true = np.array([r["ppsf"] for r in te], float)
    mape = float(np.mean(np.abs(pred-true)/true))
    # anomaly detection: residual vs predicted on all rows
    allpred = np.exp(model.predict(_features(rows)))
    resid = np.abs(np.log([r["ppsf"] for r in rows]) - np.log(allpred))
    flagged = resid > 0.25
    tp = int(sum(1 for f, r in zip(flagged, rows) if f and r["anomaly"]))
    fp = int(sum(1 for f, r in zip(flagged, rows) if f and not r["anomaly"]))
    fn = int(sum(1 for f, r in zip(flagged, rows) if not f and r["anomaly"]))
    metrics = {"test_mape_synthetic": round(mape, 4),
               "anomaly_precision_synthetic": round(tp/max(1,tp+fp),3),
               "anomaly_recall_synthetic": round(tp/max(1,tp+fn),3),
               "n_train": len(tr), "n_test": len(te), "synthetic": True}
    return model, metrics

def price_assessment(model, area, bhk, sqft, price_inr, age=5, metro_km=3.0):
    row = {"area": area if area in AREAS else "Wakad", "bhk": bhk or 2,
           "sqft": sqft or 900, "age": age, "metro_km": metro_km}
    fair_ppsf = float(np.exp(model.predict(_features([row]))[0]))
    ppsf = price_inr / row["sqft"]; ratio = ppsf / fair_ppsf
    anomaly = ratio < 0.78 or ratio > 1.28
    claim = (f"Asking ₹{ppsf:,.0f}/sqft vs model fair ₹{fair_ppsf:,.0f}/sqft "
             f"({ratio:.0%})" + (" — anomaly, verify" if anomaly else " — normal range"))
    return {"fair_ppsf": round(fair_ppsf), "asking_ppsf": round(ppsf),
            "ratio": round(ratio,3), "anomaly": anomaly, "claim": claim,
            "confidence": 0.7, "synthetic_trained": True,
            "valuation_card": {"comparables_basis": "synthetic demo dataset",
                               "sample_size": 800, "period": "synthetic",
                               "note": "Replace with registered-transaction comps when lawful data is approved."}}

# ---- forecast: area CAGR model + backtest on synthetic history ----
def synthetic_history(seed=7):
    rng = random.Random(seed); hist = {}
    for area, base in AREAS.items():
        cagr = rng.uniform(0.03, 0.09); series = []
        price = base * 0.55
        for year in range(2016, 2027):
            price *= (1 + cagr + rng.gauss(0, 0.015)); series.append((year, round(price)))
        hist[area] = {"series": series, "true_cagr_synthetic": round(cagr,4)}
    return hist

def forecast_backtest(hist=None, horizon=3):
    """Train CAGR on 2016-2022, test 2023-2026. Synthetic MAPE, labelled."""
    hist = hist or synthetic_history(); errors = []
    for area, h in hist.items():
        s = dict(h["series"]); train_cagr = (s[2022]/s[2016])**(1/6)-1
        pred = s[2022]*(1+train_cagr)**horizon; true = s[2022+horizon]
        errors.append(abs(pred-true)/true)
    return {"horizon_years": horizon, "backtest_mape_synthetic": round(float(np.mean(errors)),4),
            "areas": len(hist), "synthetic": True,
            "note": "Synthetic history; publish real backtest only on real data."}

def forecast_scenarios(price_inr, years, area="Wakad", hist=None):
    from core import forecast_price
    hist = hist or synthetic_history()
    base_cagr = hist.get(area, hist["Wakad"])["true_cagr_synthetic"]
    spread = 0.015 + 0.002*years  # uncertainty widens with horizon
    out = forecast_price(price_inr, years,
                         (max(0.0, base_cagr-spread), base_cagr, base_cagr+spread))
    out.update({"area": area, "base_cagr_synthetic": base_cagr, "synthetic": True,
                "drivers": ["area price history", "metro/infra", "supply pipeline",
                            "rental yield", "interest-rate scenario"]})
    return out

class ForecastLedger:
    """Accountability: every forecast stored with inputs/assumptions."""
    def __init__(self): self.entries = []
    def record(self, listing_id, forecast):
        e = {"listing_id": listing_id, "forecast": forecast, "outcome": None}
        self.entries.append(e); return e
    def settle(self, listing_id, actual_price):
        for e in self.entries:
            if e["listing_id"] == listing_id:
                base = e["forecast"]["scenarios"]["base"]
                e["outcome"] = {"actual": actual_price,
                                "error_pct": round(abs(actual_price-base)/actual_price,4)}
        return self.entries

# ---- intent classifier (naive Bayes, pure python) ----
INTENT_DATA = {
 "verify": ["is this flat real", "check this listing fake or real", "verify broker",
            "trust score for this property", "is this builder genuine"],
 "forecast": ["future price in 5 years", "price after 10 years", "appreciation estimate",
              "will price increase", "investment growth"],
 "visit": ["book site visit", "schedule visit sunday", "see the flat tomorrow"],
 "loan": ["emi for 50 lakh loan", "home loan eligibility", "interest rate bank"],
 "negotiate": ["how much to offer", "negotiate price with broker", "counter offer"],
 "documents": ["which documents to check", "oc cc title deed", "agreement clauses"],
}
class IntentClassifier:
    def __init__(self):
        from collections import Counter, defaultdict
        self.counts = defaultdict(Counter); self.totals = Counter(); self.vocab = set()
        for label, texts in INTENT_DATA.items():
            for t in texts:
                for w in t.split():
                    self.counts[label][w] += 1; self.totals[label] += 1; self.vocab.add(w)
    def predict(self, text):
        words = text.lower().split(); best, best_score = None, -1e18
        for label in INTENT_DATA:
            s = 0.0
            for w in words:
                s += math.log((self.counts[label][w]+1)/(self.totals[label]+len(self.vocab)))
            if s > best_score: best, best_score = label, s
        return best

# ---- lead score (logistic on synthetic leads) ----
def synthetic_leads(n=600, seed=3):
    rng = random.Random(seed); rows = []
    for _ in range(n):
        budget_match = rng.random(); timeline_days = rng.choice([7,30,60,90,180])
        replies = rng.randint(0,6); preapproved = rng.random() < 0.3
        z = -2 + 2.2*budget_match + 1.5*(timeline_days<=30) + 0.35*replies + 1.2*preapproved
        p = 1/(1+math.exp(-z)); rows.append(
            {"budget_match": round(budget_match,2), "timeline_days": timeline_days,
             "replies": replies, "preapproved": int(preapproved),
             "converted": int(rng.random() < p), "synthetic": True})
    return rows

class LeadScoreModel:
    def __init__(self): self.w = np.zeros(5)
    def _x(self, r): return np.array([1, r["budget_match"], 1 if r["timeline_days"]<=30 else 0,
                                      r["replies"], r["preapproved"]], float)
    def fit(self, rows, epochs=300, lr=0.1):
        X = np.array([self._x(r) for r in rows]); y = np.array([r["converted"] for r in rows], float)
        for _ in range(epochs):
            p = 1/(1+np.exp(-X@self.w)); self.w -= lr * X.T@(p-y)/len(rows)
        pred = (1/(1+np.exp(-X@self.w)) > 0.5).astype(int)
        self.accuracy_synthetic = round(float(np.mean(pred == y)), 3); return self
    def score(self, lead):
        p = 1/(1+math.exp(-float(self._x(lead)@self.w)))
        return {"conversion_probability": round(p,3),
                "band": "hot" if p > 0.6 else "warm" if p > 0.35 else "cold",
                "synthetic_trained": True}

def train_all():
    price_model, price_metrics = train_price_model()
    lead_model = LeadScoreModel().fit(synthetic_leads())
    return {"price_model": price_model, "price_metrics": price_metrics,
            "lead_model": lead_model, "lead_accuracy_synthetic": lead_model.accuracy_synthetic,
            "forecast_backtest": forecast_backtest(),
            "intent": IntentClassifier(), "synthetic": True}

def model_cards(bundle):
    return f"""# Model cards (SYNTHETIC data — not real-world performance)
## Price anomaly / fair-price (ridge on log ppsf)
- Metrics: {bundle['price_metrics']}
- Limits: synthetic Pune-like data; retrain on lawful real comparables before any user claim.
## Forecast (area CAGR scenarios)
- Backtest: {bundle['forecast_backtest']}
- Output always a range; widening spread with horizon; not investment advice.
## Lead score (logistic)
- Synthetic accuracy: {bundle['lead_accuracy_synthetic']}
## Intent (naive Bayes)
- Labels: {list(INTENT_DATA)}; expand with real (consented) messages later.
"""
