import json
import random
import shutil
import sys
from pathlib import Path

import pytest

from extract import InvoiceRecord, cer, parse, to_docs
from synth import generate, make_invoice

HAS_TESS = shutil.which("tesseract") is not None


def test_generation_is_deterministic(tmp_path):
    a = generate(tmp_path / "a", n=3, seed=1, noise="clean")
    b = generate(tmp_path / "b", n=3, seed=1, noise="clean")
    assert a == b
    assert (tmp_path / "a" / "invoice_000.png").read_bytes() == (tmp_path / "b" / "invoice_000.png").read_bytes()


def test_total_matches_lines():
    inv = make_invoice(random.Random(3))
    total = sum(q * round(float(p) * 100) for _, q, p in inv.lines) / 100
    assert inv.total == f"{total:,.2f}"


def test_parse_tolerates_ocr_noise():
    text = "Blue Harbor Tools\nINVOICE\nInvoice No: INV — 12345\nDate: 2026 -03- 09\n...\nTotal; $1,234.50\n"
    r = parse(text)
    assert (r.invoice_no, r.date, r.vendor, r.total) == ("INV-12345", "2026-03-09", "Blue Harbor Tools", "1,234.50")


def test_validator_drops_malformed_fields():
    assert InvoiceRecord(invoice_no="INV-12", date="March 9").model_dump() == {"invoice_no": None, "date": None, "vendor": None, "total": None}


def test_cer():
    assert cer("abcd", "abcd") == 0 and cer("abcd", "abed") == 0.25 and cer("", "") == 0


def test_to_docs_feeds_agent_loader(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "llm-agent-guarded"))
    from core import Docs, ExtractiveMockModel, run_agent
    rec = InvoiceRecord(invoice_no="INV-55555", date="2026-05-01", vendor="Cedar Lane Print", total="88.10")
    to_docs({"invoice_000.png": rec}, tmp_path)
    r = run_agent("What is the total of invoice INV-55555 from Cedar Lane Print?", Docs(tmp_path), ExtractiveMockModel())
    assert r.outcome == "answered" and "88.10" in r.answer


@pytest.mark.skipif(not HAS_TESS, reason="tesseract not installed")
def test_end_to_end_ocr_small_set():
    import evaluate
    r = evaluate.run(n=5, seed=7, noise="clean")
    assert all(v == 1.0 for v in r["field_accuracy"].values())
