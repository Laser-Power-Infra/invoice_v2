"""Approved bill -> the ERP worker's freight task (erp-automation/src/freight.rs `Bill`) -> RabbitMQ erp.tasks/freight.
The transporter code comes only from the SFG data API's transporter_master (by GSTIN, then PAN, then name)."""
import json, os, re, time, urllib.request
from pathlib import Path

DATA_URL = os.environ.get("ERP_DATA_URL", "http://192.168.1.190:8090")
PAN_MAP = Path(__file__).parent / "uploads" / "transporters.json"  # not read any more (user: transporter_master only)
EXCHANGE, KEY, QUEUE = "erp.tasks", "freight", "erp.tasks.freight"  # the exchange routes key freight to QUEUE
VOUCHER = r"L[A-Za-z0-9]*-\d+"  # freight.rs is_voucher
_cache = {}


def table(name):
    """All rows of one SFG data API table, cached 10 min."""
    at, rows = _cache.get(name, (0.0, []))
    if time.time() - at > 600:
        with urllib.request.urlopen(f"{DATA_URL}/{name}?limit=100000", timeout=15) as r:  # every upload waits on it
            _cache[name] = (time.time(), rows := json.load(r))
    return rows


def sales():  # not called any more (user: transporter code from transporter_master only)
    return table("oracle_last_3_month_sale")


key = lambda s: re.sub(r"[^A-Z0-9]", "", (s or "").upper())  # 'S.N.P.LOGISTIC' == 'S.N.P LOGISTIC'


def transporter_code(bill, rows):
    """ERP code from transporter_master rows: first of GSTIN, PAN, name that gives exactly one code."""
    for field, col in (("vendor_gstin", "GSTINNO"), ("vendor_pan", "PAN"), ("vendor", "ACC NAME")):
        k = key(bill.get(field))
        codes = sorted({r["ACC CODE"] for r in rows if k and key(r.get(col)) == k and r.get("ACC CODE")})
        if len(codes) == 1:
            return codes[0], None
        if codes:
            return None, f"transporter matches several ERP codes by {col}: {' / '.join(codes)}"
    return None, (f"transporter not in transporter_master (GSTIN {bill.get('vendor_gstin') or '-'}, "
                  f"PAN {bill.get('vendor_pan') or '-'}, name {bill.get('vendor') or '-'})")


def same_voucher(erp, bill):
    """freight.rs same_voucher: ERP 'LP26Y-03449' is the bill's 'LP26-03449'."""
    (ep, _, en), (bp, _, bn) = erp.rpartition("-"), bill.rpartition("-")
    return bool(ep and bp) and en == bn and ep.startswith(bp)


def dmy(s):
    """'21/11/2026', '21.11.26' -> '21-11-2026'; anything else is returned as is and fails the check."""
    m = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{2}|\d{4})", (s or "").strip())
    return f"{int(m[1]):02d}-{int(m[2]):02d}-{'20' + m[3] if len(m[3]) == 2 else m[3]}" if m else (s or "")


def nature(v):
    return "SALE" if re.match(r"L[PBE]", v) else "ILTI" if re.match(r"L\d", v) else None


def validate(t):
    """Port of freight.rs Bill::validate, so a task the worker would mark invalid never reaches the queue."""
    ok_date = lambda d: bool(re.fullmatch(r"(0[1-9]|[12]\d|3[01])-(0[1-9]|1[0-2])-\d{4}", d))
    p = []
    if t["tnature"] not in ("SALE", "ILTI"):
        p.append("SALE or ILTI unknown: no Laser invoice numbers, or sale (LP/LB/LE) and transfer (L1) mixed in one bill")
    if not t["transporter"]:
        p.append("transporter code empty")
    if not t["bill_no"]:
        p.append("bill number empty")
    if not ok_date(t["bill_date"]):
        p.append(f"bill date {t['bill_date']!r} is not DD-MM-YYYY")
    if not t["lines"]:
        p.append("no consignment rows")
    for l in t["lines"]:
        if not any(re.fullmatch(VOUCHER, v) for v in l["vouchers"]):
            p.append(f"row {l['vehicle'] or '?'} has no Laser invoice/challan number (L...-digits)")
        if not ok_date(l["cn_date"]):
            p.append(f"CN date {l['cn_date']!r} is not DD-MM-YYYY")
    freight = sum(l["freight"] for l in t["lines"])
    if abs(freight - t["total_net_payable"]) > 0.5:
        p.append(f"rows add up to {freight:.2f}, grand total is {t['total_net_payable']:.2f}")
    return p


def build(r):
    """Parsed upload -> (task, problems). Empty problems = safe to publish."""
    bill = r.get("bill") or {}
    if r.get("error") or not bill:
        return None, ["the bill was not read"]
    lines = [{"vouchers": [v.strip() for v in (it.get("your_inv_no"), it.get("cn_no")) if v and re.fullmatch(VOUCHER, v.strip())],
              "cn_date": dmy(it.get("cn_date")), "vehicle": re.sub(r"\s", "", it.get("lorry_no") or ""),
              "fo_no": it.get("fo_no") or bill.get("fo_no") or "", "freight": float(it.get("amount") or 0)}
             for it in bill.get("items") or []]
    vouchers = [v for l in lines for v in l["vouchers"]]
    natures = {nature(v) for v in vouchers} - {None}
    problems = []
    if bill.get("other_charges"):
        problems.append(f"other/ST charges {bill['other_charges']:.2f}: the ERP worker cannot enter them yet")
    try:
        code, why = transporter_code(bill, table("transporter_master"))
    except OSError as e:
        code, why = None, f"ERP data API not reachable, no transporter code: {e}"
    if why:
        problems.append(why)
    task = {"id": f"{code or ''}:{bill.get('bill_no') or ''}", "tnature": next(iter(natures), "") if len(natures) == 1 else "",
            "transporter": code or "", "bill_no": bill.get("bill_no") or "", "bill_date": dmy(bill.get("bill_date")),
            "total_net_payable": float(bill.get("grand_total") or 0), "lines": lines}
    return task, problems + [p for p in validate(task) if p != "transporter code empty"]  # said above, with the reason


def setting(*names):
    """First of names set in the environment, else in .env next to this file (KEY=VALUE lines)."""
    env = Path(__file__).parent / ".env"
    lines = env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else []
    file = {k.strip(): v for k, v in (l.split("=", 1) for l in (l.strip() for l in lines) if "=" in l and not l.startswith("#"))}
    return next((v for k in names if (v := os.environ.get(k) or file.get(k, "").strip().strip("\"'"))), "")


def mq_url():
    return setting("MQ_URL", "RABBITMQ_URL")


def publish(task):
    """Publish one task to exchange erp.tasks with key freight; the broker routes it to erp.tasks.freight.
    The queue is not declared here (the worker owns its arguments). Publisher confirms + mandatory: if no queue
    is bound to the key, the broker returns the message and this raises instead of losing it."""
    import pika  # only sending needs it
    url = mq_url()
    if not url:
        raise RuntimeError("RABBITMQ_URL is not set in .env or the environment")
    conn = pika.BlockingConnection(pika.URLParameters(url))
    try:
        ch = conn.channel()
        ch.confirm_delivery()
        ch.exchange_declare(EXCHANGE, "topic", durable=True)
        try:
            ch.basic_publish(EXCHANGE, KEY, json.dumps(task).encode(), mandatory=True, properties=pika.BasicProperties(
                delivery_mode=2, content_type="application/json", message_id=task["id"]))
        except pika.exceptions.UnroutableError:
            raise RuntimeError(f"no queue is bound to {EXCHANGE} with key {KEY}: start the ERP worker once") from None
    finally:
        conn.close()


if __name__ == "__main__":  # self-check on made-up data, no network: python erp_task.py
    assert dmy("21/11/2026") == "21-11-2026" and dmy("1.2.26") == "01-02-2026" and dmy("21-NOV-26") == "21-NOV-26"
    assert same_voucher("LP26Y-03449", "LP26-03449") and not same_voucher("LP26Y-03449", "LP26-03450")
    m = [{"ACC CODE": "TSN01", "ACC NAME": "S.N.P LOGISTIC", "GSTINNO": None, "PAN": None},
         {"ACC CODE": "TAL07", "ACC NAME": "A L", "GSTINNO": "19AAGCA5934L1ZA", "PAN": "AAGCA5934L"},
         {"ACC CODE": "TAL04", "ACC NAME": "A L", "GSTINNO": "10AAGCA5934L1ZB", "PAN": "AAGCA5934L"}]
    assert transporter_code({"vendor": "S.N.P.LOGISTIC", "vendor_pan": "APTPP6873L"}, m) == ("TSN01", None)
    assert transporter_code({"vendor_gstin": "10AAGCA5934L1ZB", "vendor_pan": "AAGCA5934L"}, m) == ("TAL04", None)
    assert "TAL04 / TAL07" in transporter_code({"vendor_pan": "AAGCA5934L"}, m)[1]
    assert transporter_code({"vendor": "NOBODY"}, m)[0] is None
    assert nature("LP26Y-04181") == "SALE" and nature("L126031-005") == "ILTI" and nature("KOL/01947") is None
    t = {"id": "T:1", "tnature": "ILTI", "transporter": "T", "bill_no": "1", "bill_date": "21-11-2026", "total_net_payable": 100.0,
         "lines": [{"vouchers": ["L126031-005"], "cn_date": "31-10-2026", "vehicle": "WB41H1640", "fo_no": "", "freight": 100.0}]}
    assert validate(t) == [], validate(t)
    assert validate(t | {"total_net_payable": 90.0, "bill_date": "2026-11-21"}) == [
        "bill date '2026-11-21' is not DD-MM-YYYY", "rows add up to 100.00, grand total is 90.00"]
    print("ok")
