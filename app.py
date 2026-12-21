"""RealCheck (working name) web app — stdlib only, one command:
    python3 app.py            # http://127.0.0.1:8765
Offline/test mode by default (empty keys); live LLM when .env filled.
Security: HTML escaping everywhere, no server-side fetch of user URLs
(SSRF guard), upload magic-byte+size validation, report ownership (IDOR),
rate limiting, security headers, PII redaction, injection scanning."""
import html, json, os, re, secrets, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import config; config.load_env(os.path.join(os.path.dirname(__file__), ".env"))
from agents import investigate
from demo_data import DEMO_LISTINGS, GOLDEN
from platform_ops import AuthStore, RateLimiter, Store, Tracer, redact_pii, scan_untrusted, run_evals
from providers import LLMClient
from roster import ROSTER
import ml, journey, broker as broker_mod

DB_PATH = os.environ.get("REALCHECK_DB", os.path.join(os.path.dirname(__file__), "realcheck.db"))
store = Store(DB_PATH)
auth = AuthStore()
limiter = RateLimiter(limit=60, window_s=60)
tracer = Tracer()
llm = LLMClient()
_bundle = None
def bundle():
    global _bundle
    if _bundle is None: _bundle = ml.train_all()
    return _bundle

MAX_UPLOAD = 5 * 1024 * 1024
def validate_upload(data: bytes, kind: str):
    if len(data) > MAX_UPLOAD: return False, "file too large (max 5MB)"
    if kind == "pdf" and not data.startswith(b"%PDF"): return False, "not a PDF"
    if kind == "image" and not (data.startswith(b"\xff\xd8\xff") or
            data.startswith(b"\x89PNG") or data[:4] == b"RIFF"):
        return False, "not a JPEG/PNG/WebP image"
    return True, "ok"

def esc(x): return html.escape(str(x), quote=True)

CSS = """body{font-family:system-ui;margin:0;background:#0f172a;color:#e2e8f0}
main{max-width:860px;margin:auto;padding:20px} a{color:#facc15}
.card{background:#1e293b;border-radius:14px;padding:18px;margin:14px 0}
.score{font-size:52px;font-weight:800} .red{color:#f87171}.ok{color:#4ade80}
input,textarea,select,button{width:100%;padding:12px;margin:6px 0;border-radius:10px;
border:1px solid #475569;background:#0f172a;color:#e2e8f0;box-sizing:border-box}
button{background:#facc15;color:#111;font-weight:700;border:0;cursor:pointer}
small{color:#94a3b8} table{width:100%;border-collapse:collapse}
td,th{padding:8px;border-bottom:1px solid #334155;text-align:left}"""

def page(title, body):
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body><main>"
            f"<h1>🏠 RealCheck <small>(working name)</small></h1>"
            f"<nav><a href=/>Home</a> · <a href=/demo>Demo reports</a> · "
            f"<a href=/agents>Agents</a> · <a href=/methodology>Methodology</a> · "
            f"<a href=/privacy>Privacy</a> · <a href=/health>Health</a></nav>"
            f"{body}<footer><small>AI-generated decision support — not a legitimacy, "
            f"legal or investment guarantee. Sample data is labelled. "
            f"LLM mode: {esc(llm.mode)} ({esc(llm.provider)}/{esc(llm.model)})</small>"
            f"</footer></main></body></html>")

def report_html(r, title="Trust report"):
    ev = "".join(f"<tr><td>{esc(e['category'])}</td><td>{esc(e['claim'])}</td>"
                 f"<td>{esc(e['source'])}</td><td>{'+' if e['polarity']>0 else '−' if e['polarity']<0 else '0'}</td>"
                 f"<td><small>{esc(e['fingerprint'])}</small></td></tr>" for e in r["evidence"])
    flags = "".join(f"<li class=red>{esc(f)}</li>" for f in r["red_flags"]) or "<li class=ok>None strong</li>"
    attacks = "".join(f"<li>{esc(a)}</li>" for a in r["critic_attacks"])
    plan = "".join(f"<li>{esc(p)}</li>" for p in r["plan"])
    fc = r.get("forecast", {}).get("scenarios", {})
    fc_html = (f"<p>Forecast {r['forecast']['years']}y scenarios: " +
               ", ".join(f"{k} ₹{v:,}" for k, v in fc.items()) + "</p>") if fc else ""
    return page(title, f"""<div class=card><div class=score>{r['trust_score']}/100</div>
<p>Verdict: <b>{esc(r['verdict'])}</b> · Confidence: {r['confidence']} ·
Sample data: {r['sample_data']}</p>{fc_html}
<h3>Red flags</h3><ul>{flags}</ul>
<h3>Unknowns (not checked — lowers confidence)</h3><p>{esc(', '.join(r['unknowns']) or 'none')}</p>
<h3>Critic attacks</h3><ul>{attacks}</ul>
<h3>Next checks</h3><ul>{''.join(f'<li>{esc(c)}</li>' for c in r['next_checks'])}</ul></div>
<div class=card><h3>Evidence ledger (provenance)</h3><table>
<tr><th>Category</th><th>Claim</th><th>Source</th><th>+/−</th><th>Fingerprint</th></tr>{ev}</table></div>
<div class=card><h3>Supervisor plan</h3><ol>{plan}</ol></div>""")

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass  # no PII in logs
    def _send(self, body, code=200, ctype="text/html; charset=utf-8", extra=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(data)
    def _json(self, obj, code=200):
        self._send(json.dumps(obj, default=str), code, "application/json")
    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD + 100_000: return b""
        return self.rfile.read(n)
    def _session(self):
        cookie = self.headers.get("Cookie") or ""
        for part in cookie.split(";"):
            if part.strip().startswith("session="):
                return auth.sessions.get(part.strip()[8:])
        return None

    def do_GET(self):
        if not limiter.allow(self.client_address[0]):
            return self._json({"error": "rate limited"}, 429)
        u = urlparse(self.path); q = parse_qs(u.query)
        if u.path == "/":
            demos = "".join(f"<option value='{esc(d['id'])}'>{esc(d['label'])}</option>"
                            for d in DEMO_LISTINGS)
            return self._send(page("RealCheck", f"""
<div class=card><h2>Is this property real? Check before you pay.</h2>
<p>Paste a listing. A team of AI agents investigates it and returns a cited
trust report — score, confidence, red flags, unknowns, forecast range.</p>
<form method=post action=/investigate>
<textarea name=text rows=4 placeholder="2 BHK in Wakad, 920 sqft, ₹88 lakh, MahaRERA P5..."></textarea>
<label>Forecast horizon (years) <select name=years>
<option>1</option><option>2</option><option>3</option><option selected>5</option><option>10</option>
</select></label><button>Investigate listing</button></form></div>
<div class=card><h3>Or run a labelled demo</h3>
<form method=post action=/demo><select name=id>{demos}</select>
<button>Run demo investigation</button></form></div>
<div class=card><h3>Tools</h3><p>
<a href=/api/forecast?price=8500000&years=5&area=Wakad>Forecast API</a> ·
<a href=/api/emi?principal=5000000&rate=8.5&years=20>EMI API</a> ·
<a href=/api/evals>Eval suite</a> · <a href=/api/config>Key status (no values)</a>
</p></div>"""))
        if u.path == "/demo":
            items = "".join(f"<li><a href=/demo/{esc(d['id'])}>{esc(d['label'])}</a></li>"
                            for d in DEMO_LISTINGS)
            return self._send(page("Demos", f"<div class=card><h2>Demo listings (sample)</h2><ul>{items}</ul></div>"))
        if u.path.startswith("/demo/"):
            d = next((x for x in DEMO_LISTINGS if x["id"] == u.path[6:]), None)
            if not d: return self._send(page("Not found", "<p>Unknown demo.</p>"), 404)
            return self._send(report_html(self._run(d["text"], d["demo"]), d["label"]))
        if u.path == "/agents":
            rows = "".join(f"<tr><td>{esc(n)}</td><td>{esc(name)}</td><td><small>{esc(impl)}</small></td></tr>"
                           for n, name, impl in ROSTER)
            return self._send(page("Agents", f"<div class=card><h2>Agent roster</h2><table>{rows}</table></div>"))
        if u.path == "/methodology":
            return self._send(page("Methodology", """<div class=card><h2>Methodology & limitations</h2>
<p>Agents collect evidence into an append-only ledger; deterministic code computes the
weighted trust score. Missing evidence lowers confidence and is listed as unknown.
Forecasts are scenario ranges from a trained model, backtested, never one number.</p>
<p><b>Limitations:</b> sample adapters until lawful live data is approved; synthetic-trained
models until real data; not legal/investment advice; title verification needs a lawyer;
never pay token money on a score alone.</p></div>"""))
        if u.path == "/privacy":
            return self._send(page("Privacy", """<div class=card><h2>Privacy</h2>
<p>Listings you paste are processed to produce your report. PII is redacted in logs.
No messages are sent to brokers/users without consent. Channel sending is test-mode
until explicitly enabled by the owner. AI-generated content is labelled.</p></div>"""))
        if u.path == "/health":
            return self._json({"status": "ok", "llm": llm.status(),
                               "config": config.status()})
        if u.path == "/api/config":
            return self._json({"llm": llm.status(), "keys": config.status()})
        if u.path == "/api/evals":
            return self._json(run_evals(lambda t, demo=None: investigate(t, demo=demo), GOLDEN))
        if u.path == "/api/forecast":
            try:
                price = float(q["price"][0]); years = int(q.get("years", ["5"])[0])
                area = q.get("area", ["Wakad"])[0]
                return self._json(ml.forecast_scenarios(price, years, area))
            except Exception as e:
                return self._json({"error": str(e)}, 400)
        if u.path == "/api/emi":
            try:
                return self._json(journey.emi(float(q["principal"][0]),
                    float(q.get("rate", ["8.5"])[0]), int(q.get("years", ["20"])[0])))
            except Exception as e:
                return self._json({"error": str(e)}, 400)
        if u.path.startswith("/api/report/"):
            rid = u.path[len("/api/report/"):]
            rec = store.get_report(rid)
            if not rec: return self._json({"error": "not found"}, 404)
            sess = self._session()
            if rec.get("owner") and (not sess or sess["email"] != rec["owner"]):
                return self._json({"error": "forbidden"}, 403)  # IDOR guard
            return self._json(rec["report"])
        return self._send(page("Not found", "<p>Page not found.</p>"), 404)

    def _run(self, text, demo=None, years=5):
        t0 = time.time()
        scan = scan_untrusted(text)
        clean = re.sub(r"<[^>]*>", " ", text)  # strip markup from untrusted listing text
        r = investigate(redact_pii(clean), demo=demo, forecast_years=years)
        r["guardrail"] = scan
        tracer.span("web", "investigate", int((time.time()-t0)*1000))
        return r

    def do_POST(self):
        if not limiter.allow(self.client_address[0]):
            return self._json({"error": "rate limited"}, 429)
        u = urlparse(self.path); raw = self._body()
        ctype = self.headers.get("Content-Type") or ""
        if u.path == "/api/upload":
            kind = parse_qs(u.query).get("kind", ["image"])[0]
            ok, msg = validate_upload(raw, kind)
            if not ok: return self._json({"error": msg}, 400)
            from intake import intake_screenshot, intake_pdf
            out = intake_pdf(raw) if kind == "pdf" else intake_screenshot(raw)
            return self._json(out)
        if "application/json" in ctype:
            try: data = json.loads(raw or b"{}")
            except Exception: return self._json({"error": "bad json"}, 400)
        else:
            data = {k: v[0] for k, v in parse_qs(raw.decode(errors="ignore")).items()}
        if u.path == "/investigate":
            text = str(data.get("text", ""))[:5000]
            # SSRF guard: URLs in text are recorded, never fetched server-side.
            r = self._run(text, years=int(data.get("years", 5)))
            rid = secrets.token_hex(8)
            sess = self._session()
            store.save_report(rid, {"owner": sess["email"] if sess else None, "report": r})
            if "application/json" in ctype:
                return self._json({"report_id": rid, **r})
            return self._send(report_html(r))
        if u.path == "/demo":
            d = next((x for x in DEMO_LISTINGS if x["id"] == data.get("id")), None)
            if not d: return self._send(page("Not found", "<p>Unknown demo.</p>"), 404)
            return self._send(report_html(self._run(d["text"], d["demo"]), d["label"]))
        if u.path == "/api/leads":
            pipe = broker_mod.LeadPipeline(bundle()["lead_model"])
            lead = pipe.intake({**data, "timeline_days": int(data.get("timeline_days", 30)),
                                "contact": redact_pii(str(data.get("contact", "")))})
            return self._json({"lead": lead, "note": "test mode; no message sent"})
        if u.path == "/api/register":
            try:
                auth.register(str(data["email"]), str(data["password"]),
                              str(data.get("role", "buyer")))
                return self._json({"registered": True})
            except Exception as e:
                return self._json({"error": str(e)}, 400)
        if u.path == "/api/login":
            token = auth.login(str(data.get("email", "")), str(data.get("password", "")))
            if not token: return self._json({"error": "invalid credentials"}, 401)
            return self._send(json.dumps({"logged_in": True}), 200, "application/json",
                {"Set-Cookie": f"session={token}; HttpOnly; SameSite=Strict; Path=/"})
        return self._json({"error": "not found"}, 404)

def main(port=8765):
    print(f"RealCheck (working name) on http://127.0.0.1:{port}  LLM mode={llm.mode}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

if __name__ == "__main__":
    main(int(os.environ.get("PORT", "8765")))
