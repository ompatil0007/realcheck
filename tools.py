"""Phase 1-2: external data tools behind interfaces.
Sample adapters are clearly labelled SAMPLE and use demo data only.
No scraping, no access-control bypass, no fabricated live data:
real adapters plug in here once Om approves lawful data sources."""
from dataclasses import dataclass, field

@dataclass
class ToolResult:
    source: str
    data: dict
    sample: bool = True
    note: str = "SAMPLE adapter — demo data, not a live lookup"

class WebSearchTool:
    """Interface: search(query)->list[dict]. Sample returns demo hits keyed by markers."""
    def search(self, query, demo_hits=None):
        return ToolResult("web-search(sample)", {"query": query, "hits": demo_hits or []})

class MahaRERATool:
    """Interface for official-record lookup by registration number."""
    def lookup(self, rera_number, demo_record=None):
        if not rera_number:
            return ToolResult("maharera(sample)", {"found": False, "reason": "no RERA number in listing"})
        rec = demo_record or {}
        return ToolResult("maharera(sample)", {"found": bool(rec), "record": rec,
                                               "rera_number": rera_number})

class GeoTool:
    AREAS = {  # demo micro-market facts, labelled sample
        "hinjewadi": {"metro_km": 2.5, "schools_3km": 6, "hospitals_3km": 3,
                      "flood_risk": "low", "it_park_km": 1.0},
        "wakad": {"metro_km": 1.2, "schools_3km": 8, "hospitals_3km": 4,
                  "flood_risk": "low", "it_park_km": 4.0},
        "kharadi": {"metro_km": 3.0, "schools_3km": 5, "hospitals_3km": 3,
                    "flood_risk": "moderate", "it_park_km": 2.0},
        "baner": {"metro_km": 2.0, "schools_3km": 7, "hospitals_3km": 5,
                  "flood_risk": "low", "it_park_km": 5.0},
    }
    def area_facts(self, area):
        key = (area or "").strip().lower()
        return ToolResult("geo(sample)", self.AREAS.get(key, {"unknown_area": area}))

class CalendarTool:
    def __init__(self): self.events = []
    def book(self, title, when, attendees=None):
        ev = {"title": title, "when": when, "attendees": attendees or [], "sample": True}
        self.events.append(ev); return ev

def phash_bytes(data: bytes, size=8) -> str:
    """Perceptual-hash style fingerprint without image libs: average-hash over
    bytes when PIL unavailable; uses PIL average hash for real images."""
    try:
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(data)).convert("L").resize((size, size))
        px = list(img.getdata()); avg = sum(px) / len(px)
        bits = "".join("1" if p > avg else "0" for p in px)
    except Exception:
        # Deterministic byte-average hash fallback (labelled in reports)
        chunk = max(1, len(data) // (size * size)) or 1
        vals = [sum(data[i*chunk:(i+1)*chunk]) / max(1, len(data[i*chunk:(i+1)*chunk]))
                for i in range(size*size)]
        avg = sum(vals) / len(vals)
        bits = "".join("1" if v > avg else "0" for v in vals)
    return format(int(bits, 2), f"0{size*size//4}x")

def hash_distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")
