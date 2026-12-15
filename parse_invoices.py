"""Parse scanned transporter bills (page 1) + Laser freight orders (page 2) into JSON.

Used by app.py (upload dashboard). For one bill without the server:
    python parse_invoices.py bill.pdf   -> prints the parsed JSON and its problems
"""
import json, re, math, sys, unicodedata
from pathlib import Path
import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR
try:
    import pymupdf
except ImportError:  # Windows Smart App Control blocks its DLL on some PCs -> scan_pages() reads the scans instead
    pymupdf = None

AMT = r"[\d,]+\.\d{2}(?![\d.])"  # not weight 18.000 -> 18.00, not date 17.10.2026 -> 17.10
DATE = r"(?:3[01]|[12]\d|0[1-9]|[1-9])[-/.](?:1[0-2]|0[1-9]|[1-9]|[A-Za-z]{3})[-/.](?:20\d{2}|\d{2})"  # 06/10/26, 9-Oct-26, 22.10.2026; day/month range-checked
FO_NO = r"[FW][A-Z0-9]\d{2}[A-Z0-9]-[\d.]{5,6}"  # freight order FO269-00028, work order W226Y-00282
_ocr = None
OCR_THREADS = 2  # by default each OCR run used every core (~1150% CPU on the server); 2 keeps it near 200%
cv2.setNumThreads(OCR_THREADS)


# ---------- OCR -> boxes ----------
def box(x0, y0, x1, y1, t):
    t = unicodedata.normalize("NFKC", t).strip().replace("·", ".")  # full-width '：' -> ascii; date '11·06-26'.
    return {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2, "h": y1 - y0, "t": t}


def scan_pages(path):
    """Page images without pymupdf: a scanner PDF holds one JPEG per page.
    shortcut: assumes 300-DPI scans stored in page order (true for all Laser scans seen); other PDFs need pymupdf."""
    data = Path(path).read_bytes()
    jpgs = re.findall(rb"stream\r?\n(\xff\xd8.*?)\r?\nendstream", data, re.S)
    rots = [int(r) for r in re.findall(rb"/Rotate\s+(\d+)", data)]
    if not jpgs:
        raise ValueError("no JPEG page images found; this PDF needs pymupdf")
    for i, j in enumerate(jpgs):
        turn = rots[i] // 90 if len(rots) == len(jpgs) else 0
        yield np.ascontiguousarray(np.rot90(cv2.imdecode(np.frombuffer(j, np.uint8), 1), -turn))  # /Rotate is clockwise


def page_boxes(page):
    """page: a pymupdf page, or a page image from scan_pages()."""
    global _ocr
    if isinstance(page, np.ndarray):
        png = lambda rot: np.ascontiguousarray(np.rot90(page, -rot // 90))
    else:
        # shortcut: text-layer path is untested (all 3 sample PDFs are scans); words are single words, OCR boxes are lines.
        words = page.get_text("words")
        if words:
            k = 300 / 72
            return [box(w[0] * k, w[1] * k, w[2] * k, w[3] * k, w[4]) for w in words]
        png = lambda rot: page.get_pixmap(matrix=pymupdf.Matrix(300 / 72, 300 / 72).prerotate(rot)).tobytes("png")
    _ocr = _ocr or RapidOCR(intra_op_num_threads=OCR_THREADS, inter_op_num_threads=1)
    res = _ocr(png(0))[0] or []
    # Landscape bills scanned sideways: most text boxes are tall and narrow. OCR at 90 and 270 deg without the
    # per-line orientation fix (use_cls=False) so upside-down text scores low, and keep the more confident read.
    words = [b for b, t, _ in res if len(t) >= 4]
    if words and sum((b[2][1] - b[0][1]) > 1.5 * (b[2][0] - b[0][0]) for b in words) > len(words) / 2:
        reads = [_ocr(png(r), use_cls=False)[0] or [] for r in (90, 270)]
        res = max(reads, key=lambda rs: sum(s * len(t) for _, t, s in rs))
    # Deskew: scans are tilted up to ~2.5 deg, which pushes the right end of a table row onto the next line.
    # Rotate every box back by the median tilt of the wide text boxes (top edge = first two quad points).
    angs = sorted(math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0]) for b, _, _ in res if b[1][0] - b[0][0] > 150)
    a = angs[len(angs) // 2] if angs else 0.0
    c, s = math.cos(a), math.sin(a)
    out = []
    for b, t, _ in res:
        xs, ys = zip(*[(x * c + y * s, y * c - x * s) for x, y in b])
        out.append(box(min(xs), min(ys), max(xs), max(ys), t))
    return out


# ---------- helpers ----------
def clean(t):
    return t.strip().lstrip(":").strip() if t else t


def num(s):
    """Last number in the cell, so stray OCR like 'P. 74800.00' still parses."""
    found = re.findall(r"\d[\d,]*(?:\.\d+)?", s or "")
    return float(found[-1].replace(",", "")) if found else None


def lines(boxes):
    """Group boxes into text lines by vertical centre (vs the line's mean, so skewed scans don't chain), left to right."""
    out = []
    for b in sorted(boxes, key=lambda b: b["cy"]):
        if out and b["cy"] - sum(x["cy"] for x in out[-1]) / len(out[-1]) < 0.5 * b["h"]:
            out[-1].append(b)
        else:
            out.append([b])
    return [sorted(l, key=lambda b: b["x0"]) for l in out]


def text(boxes):
    """Page text line by line. Boxes far apart on a line are joined by a tab, so a place name can't run into the
    next column ('Thrissur <gap> as per our')."""
    return "\n".join("".join(("" if i == 0 else "\t" if b["x0"] - l[i - 1]["x1"] > 3 * b["h"] else " ") + b["t"]
                             for i, b in enumerate(l)) for l in lines(boxes))


_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_WORDS = {**{w: i for i, w in enumerate(_ONES)}, "twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50,
          "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_UNITS = {"thousand": 1e3, "lakh": 1e5, "lac": 1e5, "crore": 1e7}
_WORD_RE = "|".join(sorted([*_WORDS, *_UNITS, "hundred"], key=len, reverse=True))  # longest first: 'sixty' before 'six'


def words_num(s):
    """'SeventyThreeThousand FiveHundred Only' -> 73500.0. Indian units; OCR often drops the spaces."""
    if re.search(r"paise", s or "", re.I):  # '... Eighty and Fifty Paise' -> 80.50, not 130
        *rs, ps = re.split(r"\band\b", re.split(r"paise", s, flags=re.I)[0], flags=re.I)
        if rs:
            return (words_num(" ".join(rs)) or 0) + (words_num(ps) or 0) / 100 or None
    total = cur = 0
    for w in re.findall(_WORD_RE, (s or "").lower()):
        if w in _WORDS:
            cur += _WORDS[w]
        elif w == "hundred":
            cur = (cur or 1) * 100
        else:
            total, cur = total + (cur or 1) * _UNITS[w], 0
    return float(total + cur) or None


def grep(txt, pat):
    m = re.search(pat, txt, re.I)
    return clean(m.group(1)) if m else None


def find(boxes, pat, below=None):
    hits = [b for b in boxes if re.search(pat, b["t"], re.I) and (below is None or b["y0"] >= below)]
    return min(hits, key=lambda b: b["y0"]) if hits else None


def right_of(boxes, pat, val=r".+"):
    """Value box to the right of a label box on the same line."""
    for lab in sorted((b for b in boxes if re.search(pat, b["t"], re.I)), key=lambda b: b["y0"]):
        v = _right_of(boxes, lab, pat, val)
        if v:
            return v
    return None


def _right_of(boxes, lab, pat, val):
    rest = re.split(pat, lab["t"], maxsplit=1, flags=re.I)[-1].lstrip(" .:")
    m = re.match(val, rest)
    if len(rest) > 1 and m:  # OCR merged label and value: 'Carriage Regn.:NON UNION', 'TOTAL: 134000.00'
        return m.group().strip()
    c = [b for b in boxes if b is not lab and b["x0"] > lab["x0"] + 10
         and abs(b["cy"] - lab["cy"]) < lab["h"] and re.fullmatch(val, clean(b["t"]))]
    return clean(min(c, key=lambda b: abs(b["cy"] - lab["cy"]))["t"]) if c else None  # closest line wins


def below(boxes, pat):
    lab = find(boxes, pat)
    if not lab:
        return None
    c = [b for b in boxes if b["y0"] > lab["cy"] and b["x0"] < lab["x1"] + 200 and b["x1"] > lab["x0"] - 200]
    return clean(min(c, key=lambda b: b["y0"])["t"]) if c else None


def table(boxes, cols, stop_pat, key, key_pat):
    """Freight-order table. cols = {name: header regex}; the first header found is the anchor (a folded corner can
    hide 'Sr.'). Returns items as {col: [text]}: one item per line whose `key` column matches key_pat. Other lines
    are ignored, because each FO row is followed by its own Rate Basis / Remark block."""
    anchor = next((b for b in (find(boxes, p) for p in cols.values()) if b), None)
    if not anchor:  # table header not found on this scan
        return [], {}
    heads = {n: find(boxes, p, below=anchor["y0"] - 3 * anchor["h"]) for n, p in cols.items()}
    heads = {n: h for n, h in heads.items() if h}
    top = max(h["y1"] for h in heads.values())
    stop = find(boxes, stop_pat, below=top)
    bottom = stop["cy"] - 5 if stop else 1e9
    band = [b for b in boxes if top < b["cy"] < bottom and b not in heads.values()]
    items = []
    for line in lines(band):
        row = {}
        for b in line:  # column = header with the smallest horizontal gap (cells are left-aligned, headers centred)
            col = min(heads, key=lambda n: (max(0, heads[n]["x0"] - b["x1"], b["x0"] - heads[n]["x1"]),
                                            abs(heads[n]["cx"] - b["cx"])))
            row[col] = (row.get(col, "") + " " + b["t"]).strip()
        if re.search(key_pat, row.get(key, "")):
            items.append({c: [v] for c, v in row.items()})
    return items, heads


# ---------- generic bill parser (no per-vendor templates) ----------
# A new transporter format usually needs only a new synonym in one of these lists, not new code.
BUYER_PAN = "AAACL4776D"  # Laser Power & Infra: the GSTIN containing this PAN is the buyer, the other is the vendor
GSTIN = r"(?<![A-Z0-9])\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z0-9]{2}(?![A-Z0-9])"
PAN = r"(?<![A-Z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Z0-9])"
ID = r"[A-Z0-9][\w/\-]*\d[\w/\-]*(?:(?<=/)\s?\d+)?"  # bill / CN numbers: need a digit; 'RCPL/26-27/ 993' keeps its tail
VEHICLE = r"(?<![A-Z])[A-Z]{2}[-\s/]?\d{1,2}[-\s/]?[A-Z]{0,3}[-\s/]?\d{3,4}(?!\d)"
LASER_INV = r"L[A-Z0-9]{4,7}-\d{3,5}"  # Laser's own invoice / challan numbers: LP26Y-02815, L126015-004
PLACE = r"[A-Za-z][A-Za-z ]{2,}"
STOP = r"SUB\s*-?\s*TOTAL|GRAND\s*TOTAL|CONSIG\w+\s*TOTAL|NET\s*(?:BILL\s*)?A[MN]OUNT|^TOTAL|TOTAL\s*:"
TABLE_STOP = STOP + r"|C\s*GST|S\s*GST|I\s*GST|RUPEES|AMOUNT\s*IN\s*WORDS|\bNOTES?\s*:|SAC\s*/\s*HSN|Certified|IN\s*WORDS|BANK\s*DETAILS|ANNEXURE"

# Header fields: label regexes tried in priority order, then the value pattern right after the label.
HEADER = {
    "bill_no": ([r"Bi[l1I]{2}\s*N[o0]", r"Bill\s*Number", r"Invoice\s*N[o0]", r"Inv\.?\s*N[o0]"], ID),  # OCR: 'Bill' -> 'Bi11'
    "bill_date": ([r"Bi[l1I]{2,3}\s*(?:Dt|Date)", r"Invoice\s*(?:Date|Dt)", r"Dated", r"\bDate"], DATE),  # 'Bill1 Dt.'
}
# Totals: label regexes in priority order; value = amount box to the right on the same line.
TOTALS = {
    "sub_total": [r"SUB\s*-?\s*TOTAL", r"CONSIG\w+\s*TOTAL"],  # OCR: 'Consigninent'.
    "other_charges": [r"ST\.?\s*CHARGES", r"STATISTICAL\s*CHARGES", r"OTHER\s*CHARGES"],
    "grand_total": [r"GRAND\s*TOTAL", r"NET\s*(?:BILL\s*)?A[MN]OUNT", r"TOTAL\s*BILL\s*AMOUNT", r"TOTAL\s*VALUE",
                    r"NET\s*PAYABLE(?:\s*AMOUNT)?", r"PAYA?BLE\s*AMOUNT", r"INVOICE\s*VALUE",
                    r"TOTAL\s*AMOUNT", r"^TOTAL", r"\bTOTAL\s*:?$"],
}
CHARGES = "|".join(TOTALS["other_charges"])  # charge lines sit inside the table but are not consignment rows
# Ruled tables: header text with everything but A-Z/0-9 removed ('C/N NO.' -> 'CNNO'), exact match. A header split
# over two lines ('Total' / 'Amount') is joined first. SKIP columns are read only so their values don't leak into
# neighbouring columns.
SKIP = "_skip"
COLUMNS = {
    "sr": ["SRNO", "SLNO", "SNO", "SL", "SR"],
    "cn_no": ["CNNO", "CNNUMBER", "LRNO", "GRNO", "GCNNO", "CONSIGNMENTNO", "DOCKETNO", "CNOTENO", "CNOTENODATE", "LR", "GCNO"],
    "cn_date": ["CNDATE", "LRDATE", "GRDATE", "DATE", "DATEOFCN", "CNOTEDATE"],
    "lorry_no": ["LORRYNO", "TRUCKNO", "VEHICLENO", "VEHNO", "VEHICLE", "VEHICIENO", "TRUCK", "LORRYNUMBER", "TRUCKTRAILERNO"],
    "from": ["FROM", "ORIGIN", "SOURCE", "FROMSTATION", "LOADINGFROM", "FROMTO"],  # FROMTO: 'A-B' is split in tidy
    "to": ["TO", "DESTINATION", "DESTINATIO", "DEST", "TOSTATION", "DELIVERYSTATION"],
    "your_inv_no": ["YOURINVNO", "INVOICENO", "INVNO", "CHALLANNO", "PARTYSINVOICENO", "PARTYINVOICENO", "EILINVNO", "PARTYINVNO",
                    "TAXINVOICENUMBER", "INVOICE"],
    "particulars": ["PARTICULARS", "DESCRIPTION", "GOODSDESCRIPTION", "GOODS", "ITEMNAME", "DESCRIPTIO", "CONTENTS"],
    "fo_no": ["FONO", "FREIGHTORDERNO", "FREIGHTORDNO", "FONUMBER"],
    "pkgs": ["PKGS", "PKG", "PACKAGES", "PACKAGE", "NOOFPKGS", "NOOFPKG", "NOS", "QNTY"],
    "weight": ["WEIGHT", "WT", "CHARGEDWT", "WTMT", "CHWEIGHT", "ACTWTCHGWT", "CHGWT", "GROSSWT", "GROSSWTMT",
               "QUANTITY", "QUANTITYMT", "WEIGHTMTKG", "CHARGEDWTMT", "WEIGHTMT", "WEIGHTKG"],
    "rate": ["RATE", "RATEFIXED", "RATEPMT", "RATEPERMTFIXED"],
    "amount": ["AMOUNT", "AMOUNTRS", "FREIGHT", "AMT", "TOTALAMOUNT", "FREIGHTTAXABLEVALUE", "FREIGHTAMOUNT", "FRIGHT"],
    SKIP: ["TOTAL", "DLYDATE", "DELIVERYDATE", "REPORTINDATE", "REPORTINGDATE", "UNLOADINGDATE", "DATEUNLOADING",
           "DATEOFUNLOADING", "DATEOFARRIVAL", "ARRIVALDATE", "SACCODE", "TRNTIME", "DETNDAYS", "RATEPER", "SHIPMENTNO",
           "LRTOTAL", "TOTALFREIGHT", "ACTUALWT", "UNLOADINGCHARGE", "GROSSAMOUNT", "CONSIGNEE", "DLV"],
}
# Free-text bills ('Cn # : KOL/01925  Dt: 29/10/2026 ...'): records start at a CN label; label regex -> value pattern.
RECORD_START = r"C[nm]\s*#|C/?N\.?\s*No|C\s*/\s*Note\s*No|L\.?R\.?\s*No|G\.?R\.?\s*No|Consignment\s*No|Docket\s*No"
INLINE = {
    "cn_date": (r"\bDt|\bDated?", DATE),
    "lorry_no": (r"Trk\s*#|Truck\s*No|Lorry\s*No|Vehicle\s*No", VEHICLE),
    "your_inv_no": (r"Invoice\s*No|Inv\s*No|Challan\s*(?:/\s*P\.?\s*Order\s*)?No", ID),
    "from": (r"\bFrom\b", PLACE),
    "to": (r"\bTo\b", PLACE),
    "weight": (r"Wt-?Ch|Charged\s*Wt|Weight", r"\d+(?:\.\d+)?"),
    "party": (r"Party|Consignee", r"[^\n]+"),
    "rate_basis": (r"Rate", r"[A-Za-z]+"),
}
# Cell checks: a value that doesn't have its field's shape is replaced by the first match in the whole row, which
# recovers cells OCR merged together ('25/08/20261LP26Y-02555', 'JH-09BB-5311 1275.00').
SHAPES = {"cn_date": DATE, "your_inv_no": LASER_INV, "lorry_no": VEHICLE, "fo_no": FO_NO}
VENDOR_HINT = r"LOGISTIC|TRANSPORT|CARRIER|ROADWAYS|CARGO|MOVERS|TRAVELS|EXPRESS|CORPORATION|PVT|LTD|LIMITED|LLP|AGENCY|PARIVAHAN|TRANSHIP"
NUMERIC = {"pkgs", "weight", "rate", "amount", "qty", "value", "sr"}
REQUIRED = ["vendor_pan", "bill_no", "bill_date", "fo_no", "grand_total", "items"]  # PAN: some bills print no GSTIN


def missing(bill):
    """The required fields not read yet, as 'fo_no, grand_total', or None. One rule for OCR, edits and the AI."""
    return ", ".join(f for f in REQUIRED if not bill.get(f)) or None


def fix_fo(s):
    """OCR slips in FO numbers (F + series letter + year + month code 1-9/O/N/D, e.g. FO269, FR26O):
    stray '.' in the serial; a '0' as series letter or month code is the letter O."""
    if not s:
        return s
    s = re.sub(r"(?<=-)([\d.]+)", lambda m: m.group(1).replace(".", ""), s)
    s = s[0] + ("O" if s[:2] == "F0" else s[1:2]) + s[2:]
    return s[:4] + "O" + s[5:] if len(s) > 4 and s[4] == "0" else s


def fix_month(s):
    return re.sub(r"(?<=-)\w{3}(?=-)", lambda m: m.group().replace("0", "O"), s) if s else s  # 29-0CT-26


def after_label(txt, labels, val):
    """First value matching `val` right after any of `labels` (tried in order)."""
    for lab in labels:
        m = re.search(rf"(?:{lab})[\s.:#'\-]*(?:\S\s+)??({val})", txt, re.I)  # stray char: 'BillDt.:1 11/10/2026'.
        if m:
            return clean(m.group(1))
    return None


def under_label(boxes, labels, val):
    """Value printed in the box under its label ('Invoice No.' above '26-27-RKL-1124')."""
    for lab in labels:
        for b in sorted((b for b in boxes if re.search(lab, b["t"], re.I)), key=lambda b: b["y0"]):
            for x in sorted(boxes, key=lambda x: x["y0"]):
                if 0 < x["y0"] - b["y0"] < 3 * b["h"] and x["x0"] < b["x1"] and x["x1"] > b["x0"]:
                    m = re.search(val, x["t"])
                    if m:
                        return clean(m.group())
    return None


def vendor_name(boxes):
    """Tallest company-looking line in the top 30% of the page that isn't the buyer or a contact line."""
    top = max(b["y1"] for b in boxes) * 0.3
    c = [b for b in boxes if b["y0"] < top and re.search(VENDOR_HINT, b["t"], re.I)
         and not re.search(r"LASER|^For\b|^Being|@|PHONE|E-?MAIL|BANK", b["t"], re.I)]
    if c:
        return max(c, key=lambda b: b["h"])["t"]
    # Letterhead is a logo or has no company word: the signature line 'For PRAKASH PARIVAHAN' names the vendor.
    sig = next((m.group(1).strip() for b in reversed(boxes) if "LASER" not in b["t"].upper() and
                (m := re.match(r"(?:For|FOR)(?:[\s,.:\-]+|(?=[A-Z]{2}))(?:M/S\.?\s*)?([A-Za-z].{5,})", b["t"]))), None)
    return next((b["t"] for b in boxes if sig and norm(b["t"]) == norm(sig)), sig)  # same name with its spaces, if printed


def label_of(t):
    n = re.sub(r"[^A-Z0-9]", "", t.upper())
    return next((f for f, syns in COLUMNS.items() if n in syns), None)


def place(v):
    """'1KOTTAYAM ICABLES 1' -> 'KOTTAYAM ICABLES', 'PARBHANI 22-09-26' -> 'PARBHANI'."""
    v = re.sub(r"^[\W\d_]+", "", v or "")
    # stop at an invoice / vehicle number or any digit glued on: 'HOWRAHLP26Y-01817RJ-27GD-1786', 'PANIPATH15998'
    return re.split(rf"{LASER_INV}|{VEHICLE}|\s+\S*\d|\d|\|", v)[0].strip() or None


def tidy(it, origin=None):
    """Check each cell's shape, recover merged cells from the row text, then convert numbers."""
    for f in ("cn_no", "your_inv_no"):  # number wrapped over two lines: 'RCL/26-' + '27/1472', 'LP26Y-' + '01653'
        if it.get(f):
            it[f] = re.sub(r"([-/])\s+(?=\d)", r"\1", it[f])
            it[f] = re.sub(r"^(\d{3,5})\s+(L[A-Z0-9]{4,7}-)$", r"\2\1", it[f])  # wrapped halves read in the wrong order
    if it.get("sr") and not it.get("cn_no") and not re.fullmatch(r"\d{1,3}\.?", it["sr"].strip()):
        it["cn_no"] = it.pop("sr")  # CN number printed left of its header, under 'Sl No'
    m = re.fullmatch(r"([A-Za-z ]{4,}?)\s*([A-Z]{2}[-\s/]?\d{1,2}[-\s/]?[A-Z]{0,3}[-\s/]?\d{3,4})", it.get("lorry_no") or "")
    if m:  # destination merged into the lorry number: 'COOCHBEHARWB-91-6655'
        it["lorry_no"], it["to"] = m.group(2), it.get("to") or m.group(1)
    if it.get("lorry_no"):
        it["lorry_no"] = re.sub(r"^[I|](?=[A-Z]{2}[-\s]?\d)", "", it["lorry_no"])  # table rule read as 'I': 'IWB895077'
    cells = [str(v) for v in it.values() if v]
    row = " ".join(cells)
    for f, pat in SHAPES.items():
        v = it.get(f)
        if not (v and re.fullmatch(pat, v.strip(), re.I)):
            # an invoice number is not part of a vehicle number: 'NL01AF-3482' is not 'L01AF-3482'
            m = f == "your_inv_no" and re.search(pat, re.sub(VEHICLE, " ", row), re.I) or re.search(pat, row, re.I)
            it[f] = m.group().strip() if m else v
    it["fo_no"] = fix_fo(it["fo_no"])
    cn = it.get("cn_no") or ""  # date glued on: '18/07/260502/26-27', 'CAL-11334427.08.2026'; invoice no glued on
    m = re.fullmatch(rf"{DATE}(\d\S*)", cn) or re.fullmatch(rf"(\S*?\d\S*?){DATE}", cn)
    if m and len(m.group(1)) >= 3:
        cn = m.group(1)
    if cn:
        it["cn_no"] = re.sub(rf"(?<=\d){LASER_INV}$", "", cn)
    if it.get("your_inv_no"):  # a date from the next column: '03-09-26 BS2600013473/474'
        it["your_inv_no"] = re.sub(rf"^{DATE}\s+", "", it["your_inv_no"])
    # One cell holding 'BLPL/1546/26-27 17-Aug-26 HOWRAH' or '09/10/2026DHULAGARH': CN no before the date, origin after
    if not it.get("cn_no"):
        it["cn_no"] = next((m.group(1) for m in (re.match(rf"(\S*?\d\S*?)\s*{DATE}(?!\d)", c) for c in cells)
                            if m and len(m.group(1)) >= 3), None)
    if not it.get("from"):
        it["from"] = next((m.group(1) for m in (re.search(rf"{DATE}\s*([A-Za-z]{{4,}})", c) for c in cells) if m), None)
    if it.get("cn_no"):  # first token that looks like a number: '2 27037100' / 'RCL/1677 03-10-2026'
        it["cn_no"] = next((t for t in it["cn_no"].split() if len(t) >= 3 and re.search(r"\d", t)), it["cn_no"])
        it["cn_no"] = re.sub(r"/(?:Dt)?$", "", it["cn_no"])  # 'KOL/01323/Dt:09/09/2026'
    for f in ("from", "to"):  # vehicle number glued in front: 'WB11C7777DHULAGARH'
        if it.get(f):
            it[f] = re.sub(rf"^{VEHICLE}(?=[A-Za-z])", "", it[f])
    if not (it.get("to") and it.get("from")):  # route in one cell: 'KHARAGPUR TO DHULAGARH', 'DHULAGARH-GANJAM', 'HOWRAHJhunjhunu'
        f = (it.get("from") or it.get("to") or "").strip()
        m = (next((m for m in (re.fullmatch(r"([A-Za-z][A-Za-z .]{2,}?)\s+TO\s+([A-Za-z][A-Za-z .]{2,})", c.strip(), re.I)
                               for c in cells) if m), None)
             or it.get("from") and re.match(r"([A-Za-z][A-Za-z .]{2,}?)\s*-\s*([A-Za-z][A-Za-z .]{2,})", f)
             or re.match(r"([A-Z]{3,})([A-Z][a-z]{2,})", f))
        if m:
            it["from"], it["to"] = m.groups()
    for f in ("from", "to"):
        if f in it:
            it[f] = place(it[f])
    if not it.get("from") and origin:
        it["from"] = origin
    g = next((m for m in (re.fullmatch(rf"(\d{{1,3}}\.\d{{3}})\|?({AMT})", c.strip()) for c in cells) if m), None)
    if g:  # weight and rate read as one cell: '22.000|155000.00', '10.00054,000.00'
        it["weight"], it["rate"] = g.groups()
    w = it.get("weight")
    if w is None:
        m = re.search(r"\d{1,3}\.\d{3}(?!\d)", row)
        w = it["weight"] = m.group() if m else None
    m = re.match(r"\s*(\d{1,3}\.\d{3})", w or "") or re.match(r"\s*(\d+(?:\.\d+)?)\s*MT\b", w or "", re.I)
    if m:  # '20.0001': a table rule read as a trailing 1; '9MT'
        w = it["weight"] = m.group(1)
    if w is not None and not re.fullmatch(r"\d+(?:\.\d+)?", w.strip()):
        m = re.search(r"\d{1,3}\.\d{3}(?!\d)", w) or re.search(r"\d{1,3}\.\d{3}(?!\d)", row)
        it["weight"] = m.group() if m else None
    if it.get("pkgs") is not None:
        m = re.match(r"\s*(\d{1,4})(?!\.\d)", it["pkgs"])
        it["pkgs"] = m.group(1) if m else None
    if it.get("rate") is not None and not re.fullmatch(r"[\d,]+(?:\.\d+)?", it["rate"].strip()):
        m = re.match(r"\s*([\d,]+\.\d{2})", it["rate"])  # '120000.00 FIXED', '17900.0017900.00'
        it["rate"] = m.group(1) if m else None  # 'Fixed', 'FIXED RATE'
    a = it.get("amount")
    if a is None:  # amount column lost (e.g. 'Rate/FIXEDAmount' read as one header): last money value in the row
        amts = re.findall(AMT, row)
        a = it["amount"] = amts[-1] if amts else None
    if a is not None and not re.fullmatch(r"[\d,]+(?:\.\d{1,2})?", a.strip()):
        amts = re.findall(AMT, a)
        it["amount"] = amts[-1] if amts else None
    it.pop(SKIP, None)
    return {k: num(v) if k in NUMERIC and isinstance(v, str) else v for k, v in it.items()}


def score(items):
    """How believable a set of rows is: count of well-shaped fields in rows that have a CN number."""
    return sum(sum(1 for f, p in SHAPES.items() if it.get(f) and re.fullmatch(p, str(it[f]), re.I)) + 1
               for it in items if it.get("cn_no") and re.search(r"\d", str(it["cn_no"])))


def table_items(boxes, origin):
    """Ruled table: header = the line with the most known column labels (>= 3), plus short label-only lines directly
    above/below it. Header boxes overlapping horizontally form one column: joined text first ('Total'+'Amount'),
    else one label per box top-down (FROM over LORRY NO), whose cell lines map to those labels in order."""
    ls = lines(boxes)
    count = lambda l: sum(1 for b in l if label_of(b["t"]) not in (None, SKIP))
    best = max(range(len(ls)), key=lambda i: count(ls[i]), default=None)
    if best is None or count(ls[best]) < 3:
        return []
    labelish = lambda l: all(len(b["t"]) <= 25 and not re.search(r"\d", b["t"]) for b in l)
    head = list(ls[best])
    for j in (best - 1, best + 1):
        if 0 <= j < len(ls) and labelish(ls[j]):
            head += ls[j]
    groups = []
    for b in sorted(head, key=lambda b: b["y0"]):
        g = next((g for g in groups if min(b["x1"], g["x1"]) - max(b["x0"], g["x0"])
                  > 0.4 * min(b["x1"] - b["x0"], g["x1"] - g["x0"])), None)
        if g:
            g["boxes"].append(b)
            g["x0"], g["x1"] = min(g["x0"], b["x0"]), max(g["x1"], b["x1"])
        else:
            groups.append({"x0": b["x0"], "x1": b["x1"], "boxes": [b]})
    cols, used = [], set()
    for g in sorted(groups, key=lambda g: g["x0"]):
        joined = label_of("".join(b["t"] for b in g["boxes"]))
        fields = [joined] if joined else [f for f in (label_of(b["t"]) for b in g["boxes"]) if f] or [SKIP]
        fields = [SKIP if f in used else f for f in fields]
        used.update(f for f in fields if f != SKIP)
        cols.append({**g, "cx": (g["x0"] + g["x1"]) / 2, "fields": fields})
    if "amount" not in used:  # no Amount column: a 'TOTAL' column is the money column
        for c in cols:
            if norm("".join(b["t"] for b in c["boxes"])) == "TOTAL":
                c["fields"] = ["amount"]
                break
    top = max(b["y1"] for b in head)
    band = [b for b in boxes if b["cy"] > top and all(b is not h for h in head)]
    key = next((i for i, c in enumerate(cols) if c["fields"][0] in ("cn_no", "cn_date")),
               next((i for i, c in enumerate(cols) if c["fields"][0] not in ("sr", SKIP)), 0))
    raw, last_y = [], 0
    for line in lines(band):
        if any(re.search(TABLE_STOP, b["t"], re.I) for b in line):  # whole line, so the total can't leak into a row
            break
        if any(re.search(CHARGES, b["t"], re.I) for b in line):  # 'ST CHARGES 100.00' under a row is not its amount
            continue
        near = line[0]["cy"] - last_y < 2.5 * line[0]["h"]  # directly under the previous line of the row
        row = {}
        for b in line:  # nearest column by horizontal gap, then centre distance (cells left-aligned, headers centred)
            i = min(range(len(cols)), key=lambda i: (max(0, cols[i]["x0"] - b["x1"], b["x0"] - cols[i]["x1"]),
                                                       abs(cols[i]["cx"] - b["cx"])))
            row[i] = (row.get(i, "") + " " + b["t"]).strip()
        line_txt = " ".join(row.values())
        dated, money = re.search(DATE, line_txt), re.search(AMT, line_txt)
        keyed = len(row.get(key, "")) >= 3 and re.search(r"\d", row[key])
        wrapped = raw and near and not dated and not money  # 2nd line of a wrapped cell: 'RCL/26-' over '27/1472'
        split = raw and near and not keyed and not set(row) & set(raw[-1])  # right half of a tilted row: other columns
        if not split and ((keyed and not wrapped) or (dated and (money or re.search(LASER_INV, line_txt, re.I)))):
            raw.append({i: [v] for i, v in row.items()})
        elif raw and near:  # text further down (notes, charge lines) is not part of the row
            for i, v in row.items():
                raw[-1].setdefault(i, []).append(v)
        else:
            continue
        last_y = line[0]["cy"]
    items = []
    for r in raw:
        it = {}
        for i, vals in r.items():
            fs = cols[i]["fields"]
            vals = vals[:len(fs) - 1] + [" ".join(vals[len(fs) - 1:])]  # extra lines join into the last label
            for f, v in zip(fs, vals):
                it[f] = (it.get(f, "") + " " + v).strip() if f == SKIP else v
        items.append(tidy(it, origin))
    return items


def record_items(txt, origin):
    """Free-text bill: one record per CN label, fields read as 'label : value' inside the record."""
    body = re.split(STOP, txt, maxsplit=1, flags=re.I | re.M)[0]
    starts = [m.start() for m in re.finditer(RECORD_START, body, re.I)]
    recs = [body[a:b] for a, b in zip(starts, starts[1:] + [len(body)])]
    # One consignment: fields like 'Vehicle No' / 'From' may sit above the CN label, so search the record first,
    # then the text before it (where the bill's own date also sits, hence record first).
    pre = body[:starts[0]] if len(starts) == 1 else ""
    items = []
    for rec in recs:
        blk = rec + "\n" + pre
        it = {"cn_no": after_label(blk, [RECORD_START], ID)}
        it.update({f: after_label(blk, [lab], val) for f, (lab, val) in INLINE.items()})
        route = re.search(rf"{DATE}\s+([A-Za-z][A-Za-z .]{{2,}}?)(?:\s+TO\s*|(?-i:T[Oo]))([A-Za-z][A-Za-z .]*)", blk, re.I)
        if route:  # 'Dt:29/10/2026 HOWRAH To KHARAGPUR', 'HOWRAHTOKAIMUR'
            it["from"], it["to"] = route.group(1).strip(), route.group(2).strip()
        m, amts = re.search(rf"Rate[^\n]*?({AMT})", rec, re.I), re.findall(AMT, rec)
        it["amount"] = m.group(1) if m else amts[-1] if amts else None  # the amount sits on the 'Rate' line
        items.append(tidy(it, origin))
    return items


def total(boxes, labs, pat=AMT):
    """Amount right of the first label that has one."""
    return num(next((v for v in (right_of(boxes, lab, pat) for lab in labs) if v), None))


def parse_bill(boxes):
    txt = text(boxes)
    gstins = list(dict.fromkeys(re.findall(GSTIN, txt)))
    vendor_gstin = next((g for g in gstins if BUYER_PAN not in g), None) or next(  # 'GSTIN:27AABCM9984D1Z4StateCode'
        (g for g in re.findall(r"GSTIN\W*(\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z0-9]{2})", txt) if BUYER_PAN not in g), None)
    m = re.search(r"Being.*?from\s*[-:]?\s*([A-Za-z][A-Za-z\-]{2,})\s*$", txt, re.I | re.M)  # 'POLYPARK-HOWRAH'
    origin = m.group(1).upper() if m else None  # 'Being ... transportation of material from HOWRAH'
    items = max([table_items(boxes, origin), record_items(txt, origin)], key=score)
    bill = {
        "vendor": vendor_name(boxes),
        "vendor_gstin": vendor_gstin,
        "vendor_pan": vendor_gstin[2:12] if vendor_gstin else  # PAN is chars 3-12 of a GSTIN
                      next((p for p in re.findall(PAN, txt) + re.findall(r"PAN\s*(?:NO)?\W*([A-Z]{3}[A-Z0-9]{2}\d{4}[A-Z])\b", txt)
                            if p != BUYER_PAN), None),  # 2nd: a letter read as a digit, 'AAFC15843K' 
        "buyer_gstin": next((g for g in gstins if BUYER_PAN in g), None),
        **{f: after_label(txt, labs, val) for f, (labs, val) in HEADER.items()},
        "fo_no": fix_fo(grep(re.sub(r"\b(F[A-Z0])-(?=\d{2}[A-Z0-9]-)", r"\1", txt), f"({FO_NO})")),  # 'FO-267-00082' 
        "items": items,
        **{f: total(boxes, labs) for f, labs in TOTALS.items()},
        "amount_in_words": grep(txt, r"in\s*words\s*[-:]?\s*(?:Indian\s*)?(?:Rupees\s*)?(.+?ONLY)")
                           or grep(txt, r"(?:RUPEES|TOTAL\s*:)\s*(.+?ONLY)"),
    }
    # Amount printed without a decimal point ('₹73,50000') is unreadable as money: fall back to the amount in words.
    words = words_num(bill["amount_in_words"])
    if not bill["grand_total"] or words == (bill["sub_total"] or 0) + (bill["other_charges"] or 0):
        bill["grand_total"] = words or bill["grand_total"]  # total label misread ('Net Bill Anount')
    # Bills printing whole rupees ('NET PAYABLE AMOUNT 88000'): used when nothing else was read, or when it equals the
    # rows and the words don't ('Eighty elght thousand'). 5+ characters, so an HSN code '9967' on the line isn't taken.
    whole, rows = total(boxes, TOTALS["grand_total"], r"\d[\d,]{4,}"), sum(i.get("amount") or 0 for i in items)
    if whole and (not bill["grand_total"] or whole == rows != bill["grand_total"]):
        bill["grand_total"] = whole
    ch = [num(a[-1]) for l in lines(boxes) if any(re.search(CHARGES, b["t"], re.I) for b in l)
          and (a := re.findall(AMT, " ".join(b["t"] for b in l)))]
    if len(ch) > 1:  # one charge line per consignment
        bill["other_charges"] = sum(ch)
    # Bill-number prefix read with 1/0 for I/O ('RT1/0764') while the page also prints 'RTI/': trust the letters
    m = re.match(r"[A-Z]*[01][A-Z01]*(?=/)", bill["bill_no"] or "")
    if m and (alt := m.group().replace("1", "I").replace("0", "O")) and re.search(rf"(?<![A-Z0-9]){alt}/", txt):
        bill["bill_no"] = alt + bill["bill_no"][m.end():]
    # Values printed under their labels, and a bill date with no label next to the bill number
    bill["bill_no"] = bill["bill_no"] or under_label(boxes, HEADER["bill_no"][0], ID)
    if bill["bill_no"] and not bill["bill_date"]:
        bill["bill_date"] = grep(txt, rf"{re.escape(bill['bill_no'])}[^\n]*?({DATE})")
    bill["bill_date"] = bill["bill_date"] or under_label(boxes, HEADER["bill_date"][0], DATE)
    if len(items) == 1 and items[0].get("amount") is None:
        items[0]["amount"] = bill["sub_total"] or bill["grand_total"]
    bill["missing"] = missing(bill)
    return bill


# ---------- freight order (Laser's own fixed layout) ----------
FO_COLS = {"sr": r"^Sr", "order_no": r"^Number$", "from": r"^From\s*P", "to": r"^To\s*P",
           "valid_from": r"^From$", "valid_to": r"^To$", "rate": r"^Rate$", "qty": r"Quantity", "value": r"^Value$"}


def parse_fo(boxes):
    raw, heads = table(boxes, FO_COLS, r"PAN\s*No|Authori[sz]ed", "valid_from", DATE)
    items = []
    for i, r in enumerate(raw, 1):
        it = {c: " ".join(r.get(c, [])) for c in FO_COLS}
        it = {k: num(v) if k in NUMERIC else v for k, v in it.items()}
        it["sr"] = it["sr"] or float(i)  # OCR often drops the lone "1"; Sr is just the row number
        dates = re.findall(DATE, it["valid_from"])
        if len(dates) == 2 and not it["valid_to"]:  # 'To' header misread, both dates fell under 'From'
            it["valid_from"], it["valid_to"] = dates
        if not it["rate"] and it["qty"] and it["value"]:  # rate misread ('1,34.000.00' -> 0)
            it["rate"] = it["value"] / it["qty"]
        items.append(it)
    remark = None
    lab = find(boxes, r"^Remark")
    if lab:  # remark text sits between the label and the "Valid" columns, until a big vertical gap
        right = heads.get("valid_from", {"x0": 1e9})["x0"]
        blk = [b for b in boxes if b is not lab and b["y0"] >= lab["y0"] - 10 and b["x0"] >= lab["x0"] - 30 and b["x0"] < right]
        keep = []
        for l in lines(blk):
            if keep and l[0]["y0"] - keep[-1][0]["y1"] > 80:
                break
            keep.append(l)
        remark = clean(" ".join(b["t"] for l in keep for b in l))
    fo_no = right_of(boxes, r"^F\.?[O0]\.?\s*N[o0]")
    return {
        "fo_no": fix_fo(grep(fo_no or "", f"({FO_NO})") or fo_no),  # 'v:FO269-00064' 
        "fo_date": fix_month(right_of(boxes, r"F\.?[O0]\.?\s*Date")),
        "transporter": below(boxes, r"orter\s*:"),
        "ref_no": right_of(boxes, r"^REF\.?\s*NO"),
        "ref_date": fix_month(right_of(boxes, r"REF\.?\s*DATE")),
        "currency": right_of(boxes, r"rrency"),  # 'Cu' is often lost in the folded corner
        "items": items,
        "rate_basis": right_of(boxes, r"Rate\s*Basis"),
        "carriage_regn": right_of(boxes, r"Carriage\s*Regn"),
        "carriage_type": right_of(boxes, r"Carriage\s*Type"),
        "remark": remark,
    }


def parse_wo(boxes):
    """Laser work order (sent instead of a freight order for some internal transfers). Same keys as a freight order.
    shortcut: reads only number, date and total value; add the table columns if work orders become common."""
    txt = text(boxes)
    value = num(right_of(boxes, r"Total\s*Order\s*Val", AMT))
    return {
        "type": "WORK ORDER",
        "fo_no": after_label(txt, [r"Work\s*Order\s*No"], ID),
        "fo_date": after_label(txt, [r"Work\s*Order\s*No[^\n]*?Date"], DATE),
        "items": [{"sr": 1.0, "rate": value, "qty": 1.0, "value": value}] if value else [],
    }


def norm(v):
    if v is None:
        return ""
    return re.sub(r"[\s,\"']", "", unicodedata.normalize("NFKC", str(v))).lstrip(":").upper()


def match_check(bill, fo):
    """Does the transporter's bill agree with Laser's freight order?"""
    items, rows = bill.get("items") or [], fo.get("items") or []
    # OCR can't separate O/Q in 'FO266' vs 'FQ266'; some bills print an extra zero: 'FO268-000234'
    fo_key = lambda s: re.sub(r"-0+", "-", norm(s).replace("Q", "O"))
    # A bill can cover several trips or several FO rows: its freight must be a whole number of trips at an FO row's
    # rate (up to the FO quantity), or the sum of the FO rows. Weight-based orders ('Based on Challan') can't be
    # checked on the total, so there the bill's rate must equal the FO rate (per MT on the bill = 1000 x per kg).
    freight = (bill.get("sub_total") or sum(i.get("amount") or 0 for i in items)
               or (bill.get("grand_total") or 0) - (bill.get("other_charges") or 0))
    rates = [r["rate"] for r in rows if r.get("rate")]
    trips = min(int(sum(r.get("qty") or 1 for r in rows)), 100)
    unit = any(i.get("rate") and abs(i["rate"] - k * r) < 0.01 for i in items for r in rates for k in (1, 1000))
    base = bill.get("sub_total") or sum(i.get("amount") or 0 for i in items)  # no sub total printed: the rows must add up
    return {
        "rows_total": base,  # the page shows this, so it never recomputes the rule
        "fo_no_match": fo_key(bill.get("fo_no")) == fo_key(fo.get("fo_no")) != "",
        "rate_match": bool(freight and rates) and (unit or abs(freight - sum(rates)) < 0.01 or any(
            abs(freight - k * r) < 0.01 for r in rates for k in range(1, trips + 1))),
        "bill_freight": freight,
        "fo_rates": rates,
        "totals_add_up": not base or abs(base + (bill.get("other_charges") or 0) - (bill.get("grand_total") or 0)) < 1.01,
    }


def parse_pages(name, pages):
    """pages = one list of text boxes per page."""
    out = {"file": name}
    for i, boxes in enumerate(pages):
        # the title line (OCR may split it: 'FREI GHT ORDER'), not a 'Freight Order Ref' mention
        titles = {re.sub(r"[^A-Z]", "", b["t"].upper()) for b in boxes}  # 'FREIGHT ORDER.' 
        if "FREIGHTORDER" in titles:
            out["freight_order"] = parse_fo(boxes)
        elif "WORKORDER" in titles:
            out["freight_order"] = parse_wo(boxes)
        elif "bill" not in out and len(boxes) >= 10:  # skip blank or near-empty pages (duplex back side)
            out["bill"], out["bill_page"] = parse_bill(boxes), i  # ai_fill sends this page
    if "bill" in out and "freight_order" in out:
        bill, fo = out["bill"], out["freight_order"]
        key = lambda s: re.sub(r"[^A-Z0-9]", "", (s or "").upper())
        v, t = key(bill.get("vendor")), key(fo.get("transporter"))
        if len(t) >= 6 and v != t and v.endswith(t):  # page fold hides the start of the FO's transporter name
            fo["transporter"] = bill["vendor"]
        for it in bill.get("items") or []:  # 'DHULAGARHAMTALA': origin and destination glued, the FO knows the origin
            o = next((key(r.get("from")) for r in fo.get("items") or [] if len(key(r.get("from"))) >= 4
                      and key(it.get("from")).startswith(key(r["from"])) and key(it.get("from")) != key(r["from"])), None)
            if o and not it.get("to"):
                it["from"], it["to"] = it["from"][:len(o)], it["from"][len(o):].strip()
        out["match"] = match_check(bill, fo)
    return out


def parse_pdf(path):
    return parse_pages(path.name, [page_boxes(page) for page in (pymupdf.open(path) if pymupdf else scan_pages(path))])


CHECKS = ("fo_no_match", "rate_match", "totals_add_up")


def reasons(r):
    """Why a parsed PDF is not correct; empty list = correct (all required fields read, bill agrees with the FO)."""
    if r.get("error"):
        return ["error"]
    bill, fo, m = r.get("bill") or {}, r.get("freight_order") or {}, r.get("match") or {}
    out = [f"missing {k}" for k in re.split(r",\s*", bill.get("missing") or "") if k]  # 'fo_no, grand_total'
    if not fo.get("fo_no"):
        return out + ["no freight order read"]
    return out + [k for k in CHECKS if not m.get(k)]


if __name__ == "__main__":  # python parse_invoices.py bill.pdf -> parsed JSON, for checking one bill without the server
    sys.stdout.reconfigure(encoding="utf-8")
    r = parse_pdf(Path(sys.argv[1]))
    print(json.dumps(r | {"problems": reasons(r)}, indent=2, ensure_ascii=False))
