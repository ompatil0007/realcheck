"""
Phase 1: Intake extraction (deterministic first, LLM second).

Lesson: extract what code can extract reliably (price, BHK, area,
RERA number, phone) with regex; use the LLM later for messy meaning.
Never let a model invent a price or a registration number.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass


@dataclass
class Listing:
    raw_text: str
    price_inr: int | None = None
    bhk: float | None = None
    area_sqft: int | None = None
    rera_number: str | None = None
    phone: str | None = None
    url: str | None = None

    def missing_fields(self) -> list[str]:
        fields = ("price_inr", "bhk", "area_sqft", "rera_number")
        return [f for f in fields if getattr(self, f) is None]


def _price(text: str) -> int | None:
    m = re.search(r"(?:₹|rs\.?|inr)?\s*([\d,.]+)\s*(cr|crore|lakh|lac|l)\b", text, re.I)
    if m:
        value = float(m.group(1).replace(",", ""))
        unit = m.group(2).lower()
        return int(value * (10_000_000 if unit in ("cr", "crore") else 100_000))
    m = re.search(r"₹\s*([\d,]{5,})", text)
    return int(m.group(1).replace(",", "")) if m else None


def extract_listing(text: str) -> Listing:
    listing = Listing(raw_text=text)
    listing.price_inr = _price(text)
    m = re.search(r"(\d(?:\.\d)?)\s*bhk", text, re.I)
    listing.bhk = float(m.group(1)) if m else None
    m = re.search(r"([\d,]+)\s*(?:sq\.?\s*ft|sqft|sft)\b", text, re.I)
    listing.area_sqft = int(m.group(1).replace(",", "")) if m else None
    # MahaRERA numbers look like P52100012345 (letter + 11 digits)
    m = re.search(r"\b([A-Z]\d{11})\b", text)
    listing.rera_number = m.group(1) if m else None
    m = re.search(r"\b([6-9]\d{9})\b", text)
    listing.phone = m.group(1) if m else None
    m = re.search(r"https?://\S+", text)
    listing.url = m.group(0) if m else None
    return listing


if __name__ == "__main__":
    sample = ("2 BHK flat in Hinjewadi, 850 sqft, ₹72 lakh. "
              "MahaRERA P52100012345. Call 9876543210")
    listing = extract_listing(sample)
    print(asdict(listing))
    print("missing:", listing.missing_fields())

# --- Phase 1 extensions: multimodal interfaces + richer extraction ---
AREAS = ["Hinjewadi", "Wakad", "Kharadi", "Baner", "Balewadi", "Viman Nagar",
         "Hadapsar", "Magarpatta", "Kothrud", "Aundh", "Pimpri", "Chinchwad"]

def extract_area(text: str):
    low = text.lower()
    for a in AREAS:
        if a.lower() in low:
            return a
    return None

def intake_text(text: str) -> dict:
    listing = extract_listing(text)
    return {"listing": asdict(listing), "area": extract_area(text),
            "missing_fields": listing.missing_fields(),
            "questions": [f"Please share {f.replace('_', ' ')}"
                          for f in listing.missing_fields()],
            "source_kind": "text"}

def intake_link(url: str, fetched_text: str | None = None) -> dict:
    """Link intake: caller supplies fetched text (lawful fetch only).
    Without it we record the URL and ask for a screenshot/text — no scraping bypass."""
    if fetched_text:
        out = intake_text(fetched_text); out["source_kind"] = "link"; return out
    return {"listing": {"url": url}, "area": None,
            "missing_fields": ["price_inr", "bhk", "area_sqft", "rera_number"],
            "questions": ["Could not read that link directly — please paste the "
                          "listing text or a screenshot."],
            "source_kind": "link-unread"}

def intake_screenshot(image_bytes: bytes, ocr=None) -> dict:
    """Screenshot/photo intake via OCR interface. Default: no OCR engine
    configured -> honest unknown, photo hash still computed for forensics."""
    from tools import phash_bytes
    result = {"source_kind": "screenshot", "photo_phash": phash_bytes(image_bytes)}
    if ocr is None:
        result.update({"listing": {}, "missing_fields": ["price_inr", "bhk",
                       "area_sqft", "rera_number"],
                       "questions": ["OCR not configured yet — please also paste "
                                     "the listing text."]})
        return result
    result.update(intake_text(ocr(image_bytes))); result["source_kind"] = "screenshot"
    return result

def intake_pdf(pdf_bytes: bytes) -> dict:
    """Brochure PDF intake: naive text-layer extraction (stdlib only).
    Scanned PDFs return honest empty text for OCR plug-in later."""
    import re as _re
    raw = pdf_bytes.decode("latin-1", errors="ignore")
    chunks = _re.findall(r"\(([^()]{2,})\)", raw)
    text = " ".join(chunks)
    out = intake_text(text) if text.strip() else {
        "listing": {}, "area": None,
        "missing_fields": ["price_inr", "bhk", "area_sqft", "rera_number"],
        "questions": ["No text layer found in PDF (scanned?) — OCR plug-in needed."]}
    out["source_kind"] = "pdf"; out["extracted_chars"] = len(text)
    return out

def intake_voice(transcript: str | None = None) -> dict:
    """Voice-note intake interface (English/Hindi/Marathi STT plugs in here)."""
    if not transcript:
        return {"source_kind": "voice", "listing": {},
                "missing_fields": ["price_inr", "bhk", "area_sqft", "rera_number"],
                "questions": ["Speech-to-text not configured yet — please type "
                              "or paste the listing."]}
    out = intake_text(transcript); out["source_kind"] = "voice"; return out
