# ocr-ingest

OCR for scanned-looking invoices: generate a synthetic labeled set, run Tesseract, extract fields into a pydantic-validated record, and measure accuracy. Extracted records can be written as `.txt` docs that `llm-agent-guarded`'s loader searches.

Built in December 2026 as a demonstration. All documents are synthetic (generated from a seed); no real people, companies or personal data.

## Files

| File | What it is |
|---|---|
| `synth.py` | Renders A4 invoices (vendor, invoice number, date, 2–5 line items, total) with Pillow. `scan` mode adds ±1.5° rotation, Gaussian blur and salt-and-pepper speckle on ~0.7% of pixels. |
| `extract.py` | `pytesseract` OCR (`--psm 4`), regex field extraction tolerant of OCR spacing/dash errors, `InvoiceRecord` validators that drop malformed values, CER, and `to_docs` for the agent loader. |
| `evaluate.py` | Generates N documents, OCRs them, reports per-field accuracy, documents with every field right, mean character error rate on the header lines, and seconds per page. |
| `results-scan-200.json` | Raw output of the 200-document `scan` run below. |
| `tests/` | 7 tests: deterministic generation, totals, noisy-text parsing, validators, CER, the agent-loader hand-off, and a 5-page end-to-end OCR run. |

## Run

```bash
sudo apt-get install tesseract-ocr      # or: brew install tesseract
pip install -r requirements.txt
python -m pytest -q
python evaluate.py --n 200 --seed 11 --noise scan --out results.json
```

## Measured (Linux box, Tesseract 5.5.0, 2026-12-14)

| Set | invoice_no | date | vendor | total | All 4 fields right | Header CER | Median s/page |
|---|---|---|---|---|---|---|---|
| 200 docs, seed 11, `clean` | 1.000 | 1.000 | 1.000 | 1.000 | 200/200 | 0.000 | 0.226 |
| 200 docs, seed 11, `scan` | 0.970 | 0.995 | 0.890 | 0.965 | 168/200 | 0.0548 | 0.231 |

`python -m pytest -q`: 7 passed.

Typical misses on the `scan` set (see `results-scan-200.json`): stray punctuation from speckle around the vendor name ("- Granite Data Services", "Cedar Lane Print -"), letter confusions ("Toois" for "Tools", "Ba kery"), and the invoice number or total line not recognised at all. Obvious next steps would be trimming leading/trailing punctuation, fuzzy-matching vendors against a known list, and a denoise/deskew pass before OCR; they were not applied, so the numbers above are the plain baseline.
