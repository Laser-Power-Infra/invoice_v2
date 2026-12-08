"""AI fallback: when OCR could not read required bill fields, send the bill page to Claude and ask only for those.
Same call shape as auto_ocr (anthropic SDK, messages.parse + Pydantic). Values are shape-checked before use, and
fields the model marks uncertain are left unread. Any failure leaves the OCR result as it was."""
import base64, os, re
from pathlib import Path
from pydantic import BaseModel
import parse_invoices as P

MODEL = "claude-opus-5-5"


class Row(BaseModel):  # every field required: optional fields made the API reject the schema (auto_ocr)
    cn_no: str
    cn_date: str
    lorry_no: str
    your_inv_no: str
    fo_no: str
    from_place: str
    to_place: str
    amount: float


class Fill(BaseModel):
    vendor_gstin: str
    vendor_pan: str
    bill_no: str
    bill_date: str
    fo_no: str
    grand_total: float
    items: list[Row]
    uncertain: list[str]


HINTS = {
    "vendor_pan": "vendor_pan / vendor_gstin: the transporter's (seller's) PAN (10 chars, AAAAA9999A) and GSTIN, "
                  f"not the buyer Laser Power & Infra (PAN {P.BUYER_PAN})",
    "bill_no": "bill_no: the transporter's bill / invoice number, exactly as printed",
    "bill_date": "bill_date: the bill date as DD-MM-YYYY",
    "fo_no": "fo_no: Laser's freight order number, like FO26N-00027, FR26O-00102 or work order W226Y-00282. It may be "
             "printed, or written by hand in pen anywhere on the page (often at the top). Read handwriting carefully; "
             "write it in that format",
    "grand_total": "grand_total: the final amount payable (grand total / net payable), a number",
    "items": "items: one entry per consignment row: CN/LR no, CN date (DD-MM-YYYY), lorry no, Laser invoice no "
             "(starts with L, like LP26Y-03725 or L126031-005), FO no, from, to, freight amount",
}
SHAPE = {"vendor_pan": f"^{P.PAN}$", "vendor_gstin": f"^{P.GSTIN}$", "bill_no": f"^{P.ID}$",
         "bill_date": f"^{P.DATE}$", "fo_no": f"^{P.FO_NO}$"}


def api_key():
    """CLAUDE_API_KEY / ANTHROPIC_API_KEY from the environment, else from .env next to this file."""
    env = Path(__file__).parent / ".env"
    lines = env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else []
    file = dict(l.split("=", 1) for l in (l.strip() for l in lines) if "=" in l and not l.startswith("#"))
    pick = lambda k: os.environ.get(k) or file.get(k, "").strip().strip("\"'")
    return pick("ANTHROPIC_API_KEY") or pick("CLAUDE_API_KEY")


def page_jpeg(pdf, index):
    """The bill page as JPEG bytes, long side at most 2000 px."""
    import cv2
    pages = P.pymupdf.open(pdf) if P.pymupdf else P.scan_pages(pdf)
    for i, page in enumerate(pages):
        if i == index:
            if P.pymupdf:
                return page.get_pixmap(matrix=P.pymupdf.Matrix(150 / 72, 150 / 72)).tobytes("jpeg")
            k = 2000 / max(page.shape[:2])
            img = cv2.resize(page, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else page
            return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()
    raise ValueError(f"page {index} not in the PDF")


def ask(jpeg, wanted):
    import anthropic
    prompt = ("This is a scanned transporter freight bill sent to Laser Power & Infra. Our OCR could not read some "
              "fields. Read only these and leave every other field empty (\"\", 0 or []):\n- "
              + "\n- ".join(HINTS[f] for f in wanted) +
              "\nNever guess: if a field is not printed or you cannot read it with confidence, leave it empty and put "
              "its name in `uncertain`.")
    client = anthropic.Anthropic(api_key=api_key(), timeout=120)
    resp = client.beta.messages.parse(
        model=MODEL, max_tokens=16000, output_config={"effort": "low"}, output_format=Fill,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",  # a refusal is retried on another model
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(jpeg).decode()}},
            {"type": "text", "text": prompt}]}])
    if resp.parsed_output is None:
        raise RuntimeError(f"no answer (stop_reason {resp.stop_reason})")
    return resp.parsed_output, resp.model


def merge(bill, ans, wanted):
    """Copy the asked-for, well-formed, not-uncertain values into bill; return the names filled."""
    unsure, got = set(ans.uncertain), []
    if "vendor_pan" in wanted and "vendor_pan" not in unsure:
        g = ans.vendor_gstin.strip().upper()
        pan = g[2:12] if re.match(SHAPE["vendor_gstin"], g) else ans.vendor_pan.strip().upper()
        if re.match(SHAPE["vendor_pan"], pan) and pan != P.BUYER_PAN:
            bill["vendor_pan"], got = pan, got + ["vendor_pan"]
            if re.match(SHAPE["vendor_gstin"], g) and not bill.get("vendor_gstin"):
                bill["vendor_gstin"] = g
    for f in ("bill_no", "bill_date", "fo_no"):
        v = ans.__getattribute__(f).strip()
        v = P.fix_fo(re.sub(r"^(F[A-Z0])-(?=\d{2}[A-Z0-9]-)", r"\1", v.upper())) if f == "fo_no" else v  # 'FO-26O-..'
        if f in wanted and f not in unsure and v and re.match(SHAPE[f], v):
            bill[f], got = v, got + [f]
    if "grand_total" in wanted and "grand_total" not in unsure and ans.grand_total > 0:
        bill["grand_total"], got = round(ans.grand_total, 2), got + ["grand_total"]
    if "items" in wanted and "items" not in unsure and ans.items:
        bill["items"] = [{"cn_no": r.cn_no or None, "cn_date": r.cn_date or None, "lorry_no": r.lorry_no or None,
                          "your_inv_no": r.your_inv_no or None, "fo_no": P.fix_fo(r.fo_no) if r.fo_no else None,
                          "from": r.from_place or None, "to": r.to_place or None, "amount": r.amount or None}
                         for r in ans.items]
        got.append("items")
    bill["missing"] = ", ".join(f for f in P.REQUIRED if not bill.get(f)) or None
    return got


def fill(pdf, r):
    """Fill the bill's missing required fields from Claude, in place. No-op when nothing is missing or no key."""
    bill = r.get("bill") or {}
    wanted = [f for f in re.split(r",\s*", bill.get("missing") or "") if f in HINTS]
    if not wanted or not api_key():
        return
    r["ai"] = {"model": MODEL, "asked": wanted, "fields": [], "uncertain": [], "error": None}
    try:
        ans, model = ask(page_jpeg(pdf, r.get("bill_page", 0)), wanted)
        r["ai"] |= {"model": model, "fields": merge(bill, ans, wanted),
                    "uncertain": [f for f in ans.uncertain if f in wanted]}
    except Exception as e:  # no network, bad key, refusal: keep the OCR result
        r["ai"]["error"] = f"{type(e).__name__}: {e}"  # the caller (app.recheck) redoes the checks


if __name__ == "__main__":  # self-check of the merge rules, no network: python ai_fill.py
    row = Row(cn_no="0887/26-27", cn_date="31-10-2026", lorry_no="BR06GG5192", your_inv_no="LP26Y-03626",
              fo_no="FO26O-00146", from_place="HOWRAH", to_place="PATNA", amount=44000)
    ans = Fill(vendor_gstin="19AJGPS3155H1ZX", vendor_pan="", bill_no="0593/26-27", bill_date="20-11-2026",
               fo_no="FO-26O-00146", grand_total=44100, items=[row], uncertain=["bill_date"])
    b = {"vendor_pan": None, "bill_no": None, "bill_date": None, "fo_no": "X", "grand_total": None, "items": []}
    got = merge(b, ans, ["vendor_pan", "bill_no", "bill_date", "grand_total", "items"])
    assert got == ["vendor_pan", "bill_no", "grand_total", "items"], got  # bill_date uncertain, fo_no not asked
    assert b["vendor_pan"] == "AJGPS3155H" and b["vendor_gstin"] == "19AJGPS3155H1ZX" and b["fo_no"] == "X"
    assert merge(b, ans, ["fo_no"]) == ["fo_no"] and b["fo_no"] == "FO26O-00146"  # 'FO-26O-' repaired
    assert b["bill_date"] is None and b["missing"] == "bill_date" and b["items"][0]["amount"] == 44000
    bad = Fill(vendor_gstin="", vendor_pan=P.BUYER_PAN, bill_no="", bill_date="2026/11/20", fo_no="", grand_total=0,
               items=[], uncertain=[])
    b2 = {}
    assert merge(b2, bad, ["vendor_pan", "bill_date"]) == [] and "vendor_pan" not in b2  # buyer PAN, bad date refused
    print("ok")
