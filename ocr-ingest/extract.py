"""OCR + field extraction into a validated record."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, field_validator

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None


class InvoiceRecord(BaseModel):
    invoice_no: Optional[str] = None
    date: Optional[str] = None
    vendor: Optional[str] = None
    total: Optional[str] = None

    @field_validator("invoice_no")
    @classmethod
    def _inv(cls, v):
        return v if v is None or re.fullmatch(r"INV-\d{5}", v) else None

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return v if v is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else None


def ocr(path) -> str:
    if pytesseract is None:
        raise RuntimeError("pytesseract not installed")
    return pytesseract.image_to_string(str(path), config="--psm 4")


def parse(text: str) -> InvoiceRecord:
    t = text.replace("|", " ")
    inv = re.search(r"INV\s*[-\u2014\u2013]?\s*(\d{5})", t)
    dt = re.search(r"(\d{4})\s*-\s*(\d{2})\s*-\s*(\d{2})", t)
    tot = re.search(r"Total\s*[:;]?\s*\S?\s*([\d,]+\.\d{2})", t, re.I)
    vendor = next((ln.strip() for ln in t.splitlines() if ln.strip()), None)
    return InvoiceRecord(
        invoice_no=f"INV-{inv.group(1)}" if inv else None,
        date="-".join(dt.groups()) if dt else None,
        vendor=vendor,
        total=tot.group(1) if tot else None,
    )


def cer(ref: str, hyp: str) -> float:
    """Character error rate: Levenshtein distance / len(ref)."""
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, rc in enumerate(ref, 1):
        cur = [i]
        for j, hc in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rc != hc)))
        prev = cur
    return prev[-1] / len(ref)


def to_docs(records: dict, out_dir) -> list:
    """Write extracted invoices as .txt docs that llm-agent-guarded's Docs loader can search."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, rec in records.items():
        p = out / (Path(name).stem + ".txt")
        p.write_text(f"Invoice {rec.invoice_no} from {rec.vendor} dated {rec.date} has a total of {rec.total} US dollars.\n")
        paths.append(p)
    return paths
