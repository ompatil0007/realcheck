# Security

RealCheck is tested after every phase: unit + integration + E2E + security.

Covered and passing: XSS escaping of untrusted listing text, prompt-injection
flagging (listing text is data, never instructions), SSRF (user URLs are never
fetched server-side), auth/roles/IDOR (another user's report returns 403),
SQL injection, PII redaction in logs/reports, secrets never in code or
responses, upload magic-byte + size validation, rate limiting, CSP and
X-Frame-Options headers, HttpOnly/SameSite session cookies.

Secrets live only in a local `.env` (git-ignored). `.env.example` holds empty
placeholders. See KEY_SETUP.md.
