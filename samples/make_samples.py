"""Synthetic test bills: a transporter bill page + Laser freight order page, rendered to images like a scanner does,
so the upload runs the real OCR path.  uv run samples/make_samples.py  -> samples/*.pdf
All names, numbers and GSTINs are made up."""
from pathlib import Path
import pymupdf

OUT = Path(__file__).parent


def page(doc, lines):
    """lines: (x, y, text, size) in points on an A4 page."""
    p = doc.new_page(width=595, height=842)
    for x, y, t, size in lines:
        p.insert_text((x, y), t, fontsize=size, fontname="helv")
    return p


def bill(doc, s):
    rows = [(40, 50, "SHREE GANESH ROADWAYS PVT LTD", 16),
            (40, 68, "Fleet owners and transport contractors, 14 Strand Road, Howrah 711101", 8),
            (40, 82, f"GSTIN: {s['vendor_gstin']}", 9),
            (230, 120, "TAX INVOICE", 13),
            (40, 150, f"Bill No: {s['bill_no']}", 10), (380, 150, f"Bill Date: {s['bill_date']}", 10),
            (40, 168, "To: Laser Power & Infra Ltd, Uluberia, Howrah", 9),
            (40, 182, "GSTIN: 19AAACL4776D1ZQ", 9),
            (40, 200, f"FO No: {s['fo_no']}", 10),
            # table: header words far apart so OCR keeps each heading as its own box
            (40, 240, "CN NO", 8), (100, 240, "CN DATE", 8), (165, 240, "LORRY NO", 8), (240, 240, "FROM", 8),
            (305, 240, "TO", 8), (370, 240, "WEIGHT", 8), (430, 240, "RATE", 8), (495, 240, "AMOUNT", 8),
            (40, 262, "KOL/02211", 8), (100, 262, "09/11/2026", 8), (165, 262, "WB11D4472", 8), (240, 262, "HOWRAH", 8),
            (305, 262, "KHARAGPUR", 8), (370, 262, "18.500", 8), (430, 262, f"{s['rate']}", 8), (495, 262, f"{s['amount']}", 8),
            (380, 320, f"SUB TOTAL: {s['amount']}", 10),
            (380, 340, f"GRAND TOTAL: {s['amount']}", 11),
            (40, 370, f"Amount in words: Rupees {s['words']} Only", 9),
            (380, 460, "For SHREE GANESH ROADWAYS PVT LTD", 8), (420, 500, "Authorised Signatory", 8)]
    page(doc, rows)


def freight_order(doc, s):
    rows = [(40, 50, "LASER POWER & INFRA LTD", 14),
            (230, 90, "FREIGHT ORDER", 14),
            (40, 130, f"FO No: {s['fo_no_on_fo']}", 10), (380, 130, "FO Date: 07-NOV-26", 10),
            (40, 150, "Transporter :", 9), (40, 164, "SHREE GANESH ROADWAYS PVT LTD", 9),
            (380, 150, "Currency: INR", 9),
            (40, 200, "Sr", 8), (70, 200, "Number", 8), (125, 200, "From Place", 8), (200, 200, "To Place", 8),
            (275, 200, "From", 8), (335, 200, "To", 8), (395, 200, "Rate", 8), (450, 200, "Quantity", 8), (510, 200, "Value", 8),
            (40, 222, "1", 8), (70, 222, "10", 8), (125, 222, "HOWRAH", 8), (200, 222, "KHARAGPUR", 8),
            (275, 222, "07/11/2026", 8), (335, 222, "30/11/2026", 8), (395, 222, "46,500.00", 8), (450, 222, "1.000", 8),
            (510, 222, "46,500.00", 8),
            (40, 262, "Rate Basis: Fixed", 9), (40, 278, "Carriage Regn: NON UNION", 9),
            (40, 330, "PAN No: AAACL4776D", 9), (400, 380, "Authorised Signatory", 8)]
    page(doc, rows)


def scanned(doc, path):
    """Rasterise every page to a 300-DPI JPEG and keep only the images, like a scanner PDF."""
    out = pymupdf.open()
    for p in doc:
        pix = p.get_pixmap(matrix=pymupdf.Matrix(300 / 72, 300 / 72), colorspace=pymupdf.csGRAY)
        q = out.new_page(width=p.rect.width, height=p.rect.height)
        q.insert_image(q.rect, stream=pix.tobytes("jpg"))
    out.save(path, deflate=True)


SAMPLES = {
    "sample-correct.pdf": dict(vendor_gstin="19ABCPG1234K1Z5", bill_no="SGR/26-27/0418", bill_date="14/11/2026",
                               fo_no="FO26N-00142", fo_no_on_fo="FO26N-00142", rate="46,500.00", amount="46,500.00",
                               words="Forty Six Thousand Five Hundred"),
    "sample-mismatch.pdf": dict(vendor_gstin="19ABCPG1234K1Z5", bill_no="SGR/26-27/0431", bill_date="21/11/2026",
                                fo_no="FO26N-00147", fo_no_on_fo="FO26N-00142", rate="52,000.00", amount="52,000.00",
                                words="Fifty Two Thousand"),
}

if __name__ == "__main__":
    for name, s in SAMPLES.items():
        d = pymupdf.open()
        bill(d, s)
        freight_order(d, s)
        scanned(d, OUT / name)
        print("wrote", OUT / name)
