"""Phase 5: broker module + channels. Consent-first; channel adapters are
TEST MODE (record, never send) until Om approves real accounts/keys."""
import os

class ConsentRegistry:
    def __init__(self): self.records = {}
    def opt_in(self, contact, channel, purpose):
        self.records[(contact, channel)] = {"consent": True, "purpose": purpose}
    def opt_out(self, contact, channel):
        self.records[(contact, channel)] = {"consent": False, "purpose": "opted out"}
    def allowed(self, contact, channel):
        return self.records.get((contact, channel), {}).get("consent", False)

class ChannelAdapter:
    """WhatsApp/SMS/voice adapter. Live only if env keys present AND
    CHANNELS_LIVE=1 explicitly set by Om; otherwise test-mode recording."""
    def __init__(self, name, key_env):
        self.name = name; self.key_env = key_env; self.outbox = []
        self.live = bool(os.environ.get(key_env)) and os.environ.get("CHANNELS_LIVE") == "1"
    def send(self, contact, message, consent: ConsentRegistry):
        if not consent.allowed(contact, self.name):
            return {"sent": False, "reason": "no consent / opted out", "channel": self.name}
        entry = {"channel": self.name, "to": contact, "message": message,
                 "mode": "live" if self.live else "test-recorded-not-sent"}
        self.outbox.append(entry)
        if self.live:
            return {"sent": False, "reason": "live sending requires provider integration "
                    "review by Om", **entry}
        return {"sent": False, "recorded": True, **entry}

def channels():
    return {"whatsapp": ChannelAdapter("whatsapp", "WHATSAPP_ACCESS_TOKEN"),
            "sms": ChannelAdapter("sms", "SMS_API_KEY"),
            "voice": ChannelAdapter("voice", "VOICE_API_KEY")}

class LeadPipeline:
    def __init__(self, lead_model=None):
        self.leads = {}; self.lead_model = lead_model
        self.consent = ConsentRegistry(); self.channels = channels()
    def intake(self, lead):
        """Qualify: budget/area/BHK/timeline completeness + score."""
        required = ["budget", "area", "bhk", "timeline_days", "contact"]
        missing = [f for f in required if not lead.get(f)]
        lead = {**lead, "id": lead.get("id") or f"lead-{len(self.leads)+1}",
                "missing": missing, "qualified": not missing}
        if self.lead_model and not missing:
            lead["score"] = self.lead_model.score({
                "budget_match": lead.get("budget_match", 0.7),
                "timeline_days": lead["timeline_days"],
                "replies": lead.get("replies", 0),
                "preapproved": int(bool(lead.get("preapproved")))})
        self.leads[lead["id"]] = lead; return lead
    def follow_up(self, lead_id, channel="whatsapp"):
        lead = self.leads[lead_id]
        msg = (f"Hello, about your {lead.get('bhk','')}BHK search in "
               f"{lead.get('area','')} — shall I share verified options? "
               f"Reply STOP to opt out.")
        return self.channels[channel].send(lead["contact"], msg, self.consent)
    def copilot_brief(self):
        hot = [l for l in self.leads.values()
               if l.get("score", {}).get("band") == "hot"]
        return {"total_leads": len(self.leads), "hot_leads": [l["id"] for l in hot],
                "unqualified": [l["id"] for l in self.leads.values() if not l["qualified"]],
                "draft_replies": [{"lead": l["id"],
                    "draft": f"Sharing verified {l.get('bhk')}BHK options in {l.get('area')} shortly."}
                    for l in hot],
                "note": "Drafts only; broker reviews and sends."}

def listing_copy(listing):
    return (f"{listing.get('bhk','')} BHK in {listing.get('area','')}, "
            f"{listing.get('sqft','')} sqft at ₹{listing.get('price_inr',0):,}. "
            f"RERA: {listing.get('rera_number') or 'to be shared'}. "
            f"Verified details available on request.")

def find_stale_or_duplicate(listings):
    seen, flags = {}, []
    for l in listings:
        key = (l.get("phone"), l.get("price_inr"), l.get("sqft"))
        if key in seen: flags.append({"duplicate_of": seen[key], "listing": l["id"]})
        seen[key] = l["id"]
        if l.get("days_listed", 0) > 90:
            flags.append({"stale": l["id"], "days": l["days_listed"]})
    return flags

def widget_html(broker_name="Broker", api_base="/api"):
    """Embeddable lead widget (Phase 5). Posts to intake API; consent checkbox required."""
    return f"""<div class="tn-widget" style="font-family:system-ui;max-width:360px">
<h3>Ask {broker_name}</h3>
<label>Budget <input id="tn-budget" type="number"></label>
<label>Area <input id="tn-area"></label>
<label>BHK <input id="tn-bhk" type="number"></label>
<label><input id="tn-consent" type="checkbox"> I agree to be contacted. Reply STOP anytime.</label>
<button onclick="tnSend()">Request verified options</button>
<script>
async function tnSend(){{ if(!document.getElementById('tn-consent').checked)
  {{alert('Consent required');return;}}
  await fetch('{api_base}/leads',{{method:'POST',headers:{{'Content-Type':'application/json'}},
  body:JSON.stringify({{budget:+document.getElementById('tn-budget').value,
  area:document.getElementById('tn-area').value,bhk:+document.getElementById('tn-bhk').value,
  consent:true,source:'widget'}})}}); alert('Thanks — we will reach out.'); }}
</script></div>"""
