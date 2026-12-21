"""Phase 6: hardening — auth/roles, PII, injection guardrails, rate limits,
tracing/cost, cache/retry/DLQ/circuit-breaker, backup/restore, evals."""
import hashlib, hmac, json, os, re, shutil, sqlite3, time
from collections import defaultdict, deque

# --- auth: PBKDF2 password hashing, roles; passkeys plug in at deployment ---
class AuthStore:
    ROLES = {"buyer", "broker", "admin"}
    def __init__(self): self.users = {}; self.sessions = {}
    def register(self, email, password, role="buyer"):
        assert role in self.ROLES
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
        self.users[email] = {"salt": salt.hex(), "digest": digest.hex(), "role": role}
        return {"email": email, "role": role}
    def login(self, email, password):
        u = self.users.get(email)
        if not u: return None
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(),
                                     bytes.fromhex(u["salt"]), 100_000)
        if not hmac.compare_digest(digest.hex(), u["digest"]): return None
        token = hashlib.sha256(os.urandom(32)).hexdigest()
        self.sessions[token] = {"email": email, "role": u["role"]}
        return token
    def require(self, token, role=None):
        s = self.sessions.get(token)
        if not s: return False
        return role is None or s["role"] == role or s["role"] == "admin"

# --- PII redaction ---
def redact_pii(text):
    text = re.sub(r"\b[6-9]\d{9}\b", "[PHONE]", text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[EMAIL]", text)
    text = re.sub(r"\b\d{4}\s?\d{4}\s?\d{4}\b", "[AADHAAR-LIKE]", text)
    text = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[PAN]", text)
    return text

# --- prompt-injection guardrail: listing/review text is untrusted ---
INJECTION_PATTERNS = [r"ignore (all )?(previous|above) instructions",
    r"system prompt", r"you are now", r"disregard.*rules",
    r"mark (this|it) as (trusted|verified|100)", r"trust score (of )?100",
    r"developer mode", r"jailbreak"]
def scan_untrusted(text):
    hits = [p for p in INJECTION_PATTERNS if re.search(p, text, re.I)]
    return {"injection_suspected": bool(hits), "patterns": hits,
            "action": "treat as data only; never as instructions" if hits else "ok"}

# --- rate limiter ---
class RateLimiter:
    def __init__(self, limit=30, window_s=60):
        self.limit, self.window = limit, window_s
        self.hits = defaultdict(deque)
    def allow(self, key, now=None):
        now = now or time.time(); q = self.hits[key]
        while q and q[0] < now - self.window: q.popleft()
        if len(q) >= self.limit: return False
        q.append(now); return True

# --- tracing / cost ---
class Tracer:
    def __init__(self): self.spans = []
    def span(self, run_id, name, duration_ms, cost_inr=0.0, meta=None):
        self.spans.append({"run_id": run_id, "name": name,
                           "duration_ms": duration_ms, "cost_inr": cost_inr,
                           "meta": meta or {}})
    def run_summary(self, run_id):
        spans = [s for s in self.spans if s["run_id"] == run_id]
        return {"run_id": run_id, "spans": len(spans),
                "total_ms": sum(s["duration_ms"] for s in spans),
                "total_cost_inr": round(sum(s["cost_inr"] for s in spans), 4)}

# --- reliability: cache, retry, DLQ, circuit breaker ---
class TTLCache:
    def __init__(self, ttl=300): self.ttl = ttl; self.store = {}
    def get(self, key):
        v = self.store.get(key)
        return v[1] if v and time.time() - v[0] < self.ttl else None
    def put(self, key, value): self.store[key] = (time.time(), value)

def with_retry(fn, attempts=3, backoff=0.01):
    last = None
    for i in range(attempts):
        try: return fn()
        except Exception as e:
            last = e; time.sleep(backoff * (2 ** i))
    raise last

class DeadLetterQueue:
    def __init__(self): self.items = []
    def push(self, job, error): self.items.append({"job": job, "error": str(error)})
    def drain(self): items, self.items = self.items, []; return items

class CircuitBreaker:
    def __init__(self, fail_threshold=3, reset_s=30):
        self.threshold, self.reset_s = fail_threshold, reset_s
        self.failures = 0; self.opened_at = None
    def call(self, fn):
        if self.opened_at and time.time() - self.opened_at < self.reset_s:
            raise RuntimeError("circuit open")
        try:
            out = fn(); self.failures = 0; self.opened_at = None; return out
        except Exception:
            self.failures += 1
            if self.failures >= self.threshold: self.opened_at = time.time()
            raise

# --- local DB + backup/restore drill ---
class Store:
    def __init__(self, path):
        self.path = path
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS reports "
                        "(id TEXT PRIMARY KEY, created TEXT, payload TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS audit "
                        "(id INTEGER PRIMARY KEY, event TEXT, detail TEXT)")
        self.db.commit()
    def save_report(self, rid, payload):
        from datetime import datetime, timezone
        self.db.execute("INSERT OR REPLACE INTO reports VALUES (?,?,?)",
                        (rid, datetime.now(timezone.utc).isoformat(),
                         json.dumps(payload, default=str)))
        self.audit("report_saved", rid); self.db.commit()
    def get_report(self, rid):
        row = self.db.execute("SELECT payload FROM reports WHERE id=?", (rid,)).fetchone()
        return json.loads(row[0]) if row else None
    def audit(self, event, detail):
        self.db.execute("INSERT INTO audit(event, detail) VALUES (?,?)", (event, detail))
    def backup(self, dest):
        self.db.commit(); shutil.copyfile(self.path, dest); return dest
    @staticmethod
    def restore(backup_path, dest):
        shutil.copyfile(backup_path, dest); return Store(dest)

# --- evals: golden listings ---
def run_evals(investigate_fn, golden):
    """Golden: [{text, demo, expect_verdict_in, expect_red_flag_substr?}]"""
    results = []
    for g in golden:
        r = investigate_fn(g["text"], demo=g.get("demo"))
        ok = r["verdict"] in g["expect_verdict_in"]
        if g.get("expect_red_flag_substr"):
            ok = ok and any(g["expect_red_flag_substr"].lower() in f.lower()
                            for f in r["red_flags"])
        results.append({"name": g["name"], "pass": ok, "score": r["trust_score"],
                        "verdict": r["verdict"], "confidence": r["confidence"]})
    return {"passed": sum(1 for r in results if r["pass"]), "total": len(results),
            "results": results,
            "gate": "release blocked if passed < total"}
