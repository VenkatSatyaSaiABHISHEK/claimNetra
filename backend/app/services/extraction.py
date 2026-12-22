import json
import re
import time
from pathlib import Path
from typing import Optional, List, Dict, Any
import cv2
import numpy as np
try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None
from pydantic import BaseModel, Field
from app.core.config import settings

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
]

RECEIPT_EXTRACTION_PROMPT = """
You are an expert multilingual financial receipt parser and translator for Meridian Services Pvt Ltd (GSTIN: 36AAAAA0000A1Z5).
The receipt may be in English, Hindi, Telugu, Tamil, Kannada, Malayalam, Bengali, Marathi, Gujarati, Punjabi, Urdu, or mixed languages.

CRITICAL RULES:
1. Extract ONLY what is visibly present on the receipt. NEVER invent or guess missing fields.
2. Automatically detect the receipt language(s) (e.g., "English", "Hindi", "Telugu", "Tamil", "Kannada", "Malayalam", "Bengali", "Marathi", "Gujarati", "Punjabi", "Urdu", or "Hindi + English (Mixed)").
3. Provide `original_text` containing the exact verbatim text visible on the receipt in its original script/language.
4. Provide `translated_text` containing a faithful English translation of `original_text` (if already English, copy it verbatim).
5. Output `city` as the English city name (e.g. "Hyderabad", "Bengaluru", "Pune") when recognizable, so policy tier rules match accurately.
6. FINANCIAL PRESERVATION: NEVER alter original numerical amounts, currency symbols, decimal values, quantities, dates, or tax amounts. NEVER convert currency. Keep merchant names and product/item names accurate.
6. If text is blurry or translation is uncertain, set `translation_uncertain` to true and set uncertain field confidences below 0.6.
7. Distinguish clearly between subtotal (amount excluding GST), GST amount, and total (gross) amount. Do not assume GST is included or excluded without explicit evidence.
8. If amount in words is present, extract it verbatim (and translate in `translated_text` without altering figures).

Return a valid JSON object matching this schema:
{
  "detected_language": string,
  "original_text": string | null,
  "translated_text": string | null,
  "translation_uncertain": boolean,
  "vendor_name": string | null,
  "invoice_number": string | null,
  "receipt_date": "YYYY-MM-DD" | null,
  "total_amount": number | null,
  "subtotal": number | null,
  "gst_amount": number | null,
  "amount_excl_gst": number | null,
  "amount_in_words": string | null,
  "category": "Hotel" | "Meals" | "Client Meals" | "Local Travel" | "Intercity Travel" | "Laundry" | "Alcohol" | "Tobacco" | "Minibar" | "Entertainment" | "Fines" | "Personal" | "Other",
  "city": string | null,
  "currency": "INR" | string,
  "employee_name": string | null,
  "company_gstin": string | null,
  "business_purpose": string | null,
  "breakfast_included": boolean,
  "nights": number | null,
  "attendees": string | null,
  "travel_class": string | null,
  "approval_ref": string | null,
  "line_items": [
    {
      "description": string,
      "category": string | null,
      "quantity": number,
      "unit_price": number,
      "amount": number
    }
  ],
  "field_confidence": {
    "vendor_name": number,
    "invoice_number": number,
    "receipt_date": number,
    "total_amount": number,
    "gst_amount": number,
    "category": number
  }
}
"""

class ExtractedLineItemSchema(BaseModel):
    description: str = "Expense item"
    category: Optional[str] = None
    quantity: float = 1.0
    unit_price: float = 0.0
    amount: float = 0.0

class ReceiptExtractionSchema(BaseModel):
    detected_language: Optional[str] = None
    original_text: Optional[str] = None
    translated_text: Optional[str] = None
    translation_uncertain: bool = False
    translation_status: str = "TRANSLATION_FAILED"
    error_message: Optional[str] = None
    vendor_name: Optional[str] = None
    invoice_number: Optional[str] = None
    receipt_date: Optional[str] = None
    total_amount: Optional[float] = None
    subtotal: Optional[float] = None
    gst_amount: Optional[float] = None
    amount_excl_gst: Optional[float] = None
    amount_in_words: Optional[str] = None
    category: str = "Other"
    city: Optional[str] = None
    currency: str = "INR"
    employee_name: Optional[str] = None
    company_gstin: Optional[str] = None
    business_purpose: Optional[str] = None
    breakfast_included: bool = False
    nights: Optional[int] = None
    attendees: Optional[str] = None
    travel_class: Optional[str] = None
    approval_ref: Optional[str] = None
    line_items: List[ExtractedLineItemSchema] = Field(default_factory=list)
    field_confidence: Dict[str, float] = Field(default_factory=dict)

def compute_phash(file_path: Path) -> Optional[str]:
    """Compute 64-bit dHash for an image or first page of a PDF."""
    try:
        ext = file_path.suffix.lower()
        img = None
        if ext == ".pdf":
            doc = fitz.open(str(file_path))
            if len(doc) > 0:
                pix = doc[0].get_pixmap(dpi=100)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                if pix.n >= 3:
                    img = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
                else:
                    img = arr
            doc.close()
        else:
            img = cv2.imread(str(file_path), cv2.IMREAD_GRAYSCALE)

        if img is None:
            return None

        resized = cv2.resize(img, (9, 8), interpolation=cv2.INTER_AREA)
        diff = resized[:, 1:] > resized[:, :-1]
        bits = "".join(["1" if b else "0" for b in diff.flatten()])
        return f"{int(bits, 2):016x}"
    except Exception:
        return None

def phash_similarity(hash1: Optional[str], hash2: Optional[str]) -> float:
    """Return similarity percentage (0.0 to 100.0) between two 16-char hex dHashes."""
    if not hash1 or not hash2 or len(hash1) != len(hash2):
        return 0.0
    try:
        b1 = int(hash1, 16)
        b2 = int(hash2, 16)
        hamming = bin(b1 ^ b2).count("1")
        return round((1.0 - hamming / 64.0) * 100.0, 2)
    except Exception:
        return 0.0

def extract_pdf_text(file_path: Path) -> str:
    try:
        doc = fitz.open(str(file_path))
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        return text.strip()
    except Exception:
        return ""

def detect_scripts_from_text(text: str) -> str:
    """Deterministic Unicode script detector for Indian languages + English."""
    if not text or not text.strip():
        return "Unknown"
    script_ranges = [
        ("Hindi/Marathi", 0x0900, 0x097F),
        ("Bengali", 0x0980, 0x09FF),
        ("Punjabi", 0x0A00, 0x0A7F),
        ("Gujarati", 0x0A80, 0x0AFF),
        ("Tamil", 0x0B80, 0x0BFF),
        ("Telugu", 0x0C00, 0x0C7F),
        ("Kannada", 0x0C80, 0x0CFF),
        ("Malayalam", 0x0D00, 0x0D7F),
        ("Urdu", 0x0600, 0x06FF),
    ]
    counts: Dict[str, int] = {}
    latin_count = 0
    for ch in text:
        cp = ord(ch)
        if (0x0041 <= cp <= 0x005A) or (0x0061 <= cp <= 0x007A):
            latin_count += 1
            continue
        for lang, start, end in script_ranges:
            if start <= cp <= end:
                counts[lang] = counts.get(lang, 0) + 1
                break

    found = [lang for lang, c in sorted(counts.items(), key=lambda kv: -kv[1]) if c >= 2]
    if latin_count >= 5:
        found.append("English")
    if not found:
        return "English" if latin_count > 0 else "Unknown"
    if len(found) == 1:
        return found[0]
    return " + ".join(found[:3]) + " (Mixed)"


def _fallback_parse_text(text: str) -> ReceiptExtractionSchema:
    """Best-effort regex fallback when Gemini API is unavailable."""
    detected_lang = detect_scripts_from_text(text)
    is_english_only = detected_lang == "English"
    vendor = None
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if lines:
        vendor = lines[0][:120]

    inv_match = re.search(r"(?:Invoice|Bill|Inv)\s*(?:No|#|Number)?[:\s-]*([A-Z0-9-]+)", text, re.IGNORECASE)
    date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", text)
    total_match = re.search(r"(?:Total|Grand Total|Amount)\s*[:\s₹INR]*([0-9,]+\.?\d*)", text, re.IGNORECASE)
    gst_match = re.search(r"(?:GST|IGST|CGST|SGST)\s*[:\s₹INR]*([0-9,]+\.?\d*)", text, re.IGNORECASE)

    parsed_date = None
    if date_match:
        raw_d = date_match.group(1)
        if "/" in raw_d:
            parts = raw_d.split("/")
            if len(parts) == 3:
                parsed_date = f"{parts[2]}-{parts[1]}-{parts[0]}"
        else:
            parsed_date = raw_d

    total_val = float(total_match.group(1).replace(",", "")) if total_match else None
    gst_val = float(gst_match.group(1).replace(",", "")) if gst_match else None
    excl_val = round(total_val - gst_val, 2) if (total_val is not None and gst_val is not None) else None

    return ReceiptExtractionSchema(
        detected_language=detected_lang,
        original_text=text,
        translated_text=text if is_english_only else None,
        translation_uncertain=not is_english_only,
        translation_status="LANGUAGE_DETECTED" if is_english_only else "MANUAL_VERIFICATION_REQUIRED",
        vendor_name=vendor,
        invoice_number=inv_match.group(1) if inv_match else None,
        receipt_date=parsed_date,
        total_amount=total_val,
        gst_amount=gst_val,
        amount_excl_gst=excl_val,
        category="Other",
        currency="INR",
        field_confidence={
            "vendor_name": 0.5 if vendor else 0.0,
            "invoice_number": 0.5 if inv_match else 0.0,
            "receipt_date": 0.5 if parsed_date else 0.0,
            "total_amount": 0.5 if total_val else 0.0,
            "gst_amount": 0.5 if gst_val else 0.0,
            "category": 0.2,
        },
    )

def _prepare_image_bytes(file_path: Path) -> tuple[bytes, str]:
    """Optimize huge images for faster reliable OCR while preserving original file untouched."""
    ext = file_path.suffix.lower()
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".pdf": "application/pdf",
    }
    mime_type = mime_map.get(ext, "application/octet-stream")
    raw_bytes = file_path.read_bytes()
    if ext == ".pdf":
        return raw_bytes, mime_type
    try:
        arr = np.frombuffer(raw_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is not None:
            h, w = img.shape[:2]
            max_dim = max(h, w)
            if max_dim > 1800 or len(raw_bytes) > 1_200_000:
                scale = min(1800.0 / max_dim, 1.0)
                if scale < 1.0:
                    img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
                ok, enc = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
                if ok:
                    return enc.tobytes(), "image/jpeg"
    except Exception:
        pass
    return raw_bytes, mime_type


def extract_receipt_data(file_path: Path) -> tuple[ReceiptExtractionSchema, str]:
    """
    Extract structured receipt data using Gemini multimodal models with
    automatic retry & fallback, preserving original receipt untouched.
    Returns (ReceiptExtractionSchema, extraction_method).
    """
    api_key = settings.GEMINI_API_KEY
    last_error = None
    if api_key and api_key != "your_gemini_api_key_here":
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        file_bytes, mime_type = _prepare_image_bytes(file_path)

        for model_name in GEMINI_MODELS:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
                        RECEIPT_EXTRACTION_PROMPT,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )
                raw_json = json.loads(response.text)
                parsed = ReceiptExtractionSchema(**raw_json)
                if not parsed.detected_language and parsed.original_text:
                    parsed.detected_language = detect_scripts_from_text(parsed.original_text)
                if parsed.translation_uncertain or not parsed.translated_text:
                    parsed.translation_status = "MANUAL_VERIFICATION_REQUIRED"
                elif parsed.detected_language and parsed.detected_language.strip().lower() == "english":
                    parsed.translation_status = "LANGUAGE_DETECTED"
                else:
                    parsed.translation_status = "TRANSLATION_COMPLETED"
                return parsed, "GEMINI"
            except Exception as e:
                last_error = f"{model_name}: {e}"
                print(f"[Extraction] {last_error}")
                time.sleep(0.5)

    # Fallback: if PDF has embedded text, parse & detect script
    if file_path.suffix.lower() == ".pdf":
        text = extract_pdf_text(file_path)
        if text:
            parsed = _fallback_parse_text(text)
            parsed.error_message = last_error
            return parsed, "FALLBACK"

    return ReceiptExtractionSchema(
        detected_language="Unknown",
        translation_status="TRANSLATION_FAILED",
        error_message=last_error or "GEMINI_API_KEY is not configured.",
        field_confidence={
            "vendor_name": 0.0,
            "invoice_number": 0.0,
            "receipt_date": 0.0,
            "total_amount": 0.0,
            "gst_amount": 0.0,
            "category": 0.0,
        },
    ), "FALLBACK"
