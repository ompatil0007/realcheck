"""Phase 1: LLM provider config. Gemini default, env-based, no keys in code.
Offline/mock mode is explicit and labelled — never passed off as a real model."""
import os, json, urllib.request

PROVIDERS = {
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
               "model_env": "GEMINI_MODEL", "default_model": "gemini-2.5-flash",
               "key_env": "GEMINI_API_KEY"},
    "groq": {"base_url": "https://api.groq.com/openai/v1",
             "model_env": "GROQ_MODEL", "default_model": "openai/gpt-oss-120b",
             "key_env": "GROQ_API_KEY"},
}

class LLMClient:
    def __init__(self, provider=None):
        self.provider = provider or os.environ.get("LLM_PROVIDER", "gemini")
        cfg = PROVIDERS[self.provider]
        self.base_url = os.environ.get("LLM_BASE_URL", cfg["base_url"])
        self.model = os.environ.get("LLM_MODEL") or os.environ.get(cfg["model_env"], cfg["default_model"])
        self.api_key = os.environ.get(cfg["key_env"]) or os.environ.get("LLM_API_KEY")
        self.mode = "live" if self.api_key else "offline-mock"
        self.calls = []  # cost/usage log entries

    def complete(self, messages, temperature=0.2):
        """OpenAI-compatible chat. Returns (text, usage_dict)."""
        if self.mode == "offline-mock":
            self.calls.append({"provider": self.provider, "model": self.model,
                               "mode": self.mode, "cost_inr": 0.0})
            return ("[OFFLINE MOCK — no LLM key configured; deterministic "
                    "fallbacks are in use]", {"mode": self.mode})
        body = json.dumps({"model": self.model, "messages": messages,
                           "temperature": temperature}).encode()
        req = urllib.request.Request(self.base_url.rstrip("/") + "/chat/completions",
            data=body, headers={"Content-Type": "application/json",
                                "Authorization": f"Bearer {self.api_key}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
        usage = data.get("usage", {})
        self.calls.append({"provider": self.provider, "model": self.model,
                           "mode": "live", "usage": usage})
        return data["choices"][0]["message"]["content"], usage

    def status(self):
        return {"provider": self.provider, "model": self.model, "mode": self.mode,
                "key_configured": bool(self.api_key),
                "note": "Key via environment/secure entry only; never in code or chat."}
