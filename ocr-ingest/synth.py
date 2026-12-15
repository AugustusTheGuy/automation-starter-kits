"""Synthetic scanned invoices: render with Pillow, then degrade like a scan (rotation, blur, noise).

All data is generated from a seed. No real people, companies or documents.
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

DOLLAR = "$"
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/Library/Fonts", "C:/Windows/Fonts"]
VENDORS = ["Northwind Supply Co", "Blue Harbor Tools", "Cedar Lane Print", "Summit Office Goods", "Pine Ridge Labs",
           "Harbor Freight Partners", "Granite Data Services", "Maple Street Bakery"]
ITEMS = ["Paper A4 box", "Toner cartridge", "USB-C cable", "Desk lamp", "Notebook pack", "Label printer",
         "Shipping boxes", "Stapler", "Monitor arm", "Webcam"]


@dataclass
class Invoice:
    invoice_no: str
    date: str
    vendor: str
    lines: list
    total: str


def font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in FONT_DIRS:
        p = Path(d) / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def make_invoice(rng: random.Random) -> Invoice:
    n = rng.randint(2, 5)
    lines, total = [], 0
    for _ in range(n):
        qty, cents = rng.randint(1, 9), rng.randint(199, 49999)
        total += qty * cents
        lines.append((rng.choice(ITEMS), qty, f"{cents / 100:.2f}"))
    d = date(2026, 1, 1) + timedelta(days=rng.randint(0, 340))
    return Invoice(invoice_no=f"INV-{rng.randint(10000, 99999)}", date=d.isoformat(), vendor=rng.choice(VENDORS),
                   lines=lines, total=f"{total / 100:,.2f}")


def render(inv: Invoice, rng: random.Random, noise: str = "scan") -> Image.Image:
    img = Image.new("L", (1240, 1754), 255)  # A4 at 150 dpi
    d = ImageDraw.Draw(img)
    d.text((80, 80), inv.vendor, font=font(44, True), fill=0)
    d.text((80, 170), "INVOICE", font=font(36, True), fill=0)
    d.text((80, 250), f"Invoice No: {inv.invoice_no}", font=font(28), fill=0)
    d.text((80, 300), f"Date: {inv.date}", font=font(28), fill=0)
    y = 400
    d.text((80, y), "Item", font=font(26, True), fill=0)
    d.text((700, y), "Qty", font=font(26, True), fill=0)
    d.text((900, y), "Unit price", font=font(26, True), fill=0)
    d.line((80, y + 40, 1160, y + 40), fill=0, width=2)
    for item, qty, price in inv.lines:
        y += 60
        d.text((80, y), item, font=font(26), fill=0)
        d.text((700, y), str(qty), font=font(26), fill=0)
        d.text((900, y), DOLLAR + price, font=font(26), fill=0)
    y += 100
    d.text((700, y), "Total: " + DOLLAR + inv.total, font=font(32, True), fill=0)
    if noise == "clean":
        return img
    img = img.rotate(rng.uniform(-1.5, 1.5), resample=Image.BICUBIC, fillcolor=255, expand=False)
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 1.0)))
    px = img.load()
    w, h = img.size
    for _ in range(w * h // 150):  # salt-and-pepper speckle on ~0.7% of pixels
        x, yy = rng.randrange(w), rng.randrange(h)
        px[x, yy] = 0 if rng.random() < 0.5 else 255
    return img


def generate(out_dir, n: int = 40, seed: int = 7, noise: str = "scan") -> list:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    truth = []
    for i in range(n):
        inv = make_invoice(rng)
        p = out / f"invoice_{i:03d}.png"
        render(inv, rng, noise).save(p)
        truth.append({"file": p.name, **asdict(inv)})
    return truth
