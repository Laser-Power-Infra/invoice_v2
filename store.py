"""Every upload -> Postgres (DATABASE_URL), its PDF -> the S3 bucket (AWS_*), like tender-executive-automation's file_storage.
freight_bills: one row per upload, pdf_url links the PDF. freight_bill_rows: its consignment rows."""
import json
from datetime import datetime
from urllib.parse import quote
from erp_task import setting

SCHEMA = """
create table if not exists freight_bills (
  id bigserial primary key, saved_as text unique not null,
  file_name text, uploaded_at timestamptz not null default now(), uploaded_from text,
  vendor text, vendor_gstin text, vendor_pan text, bill_no text, bill_date text, fo_no text,
  sub_total numeric, other_charges numeric, grand_total numeric,
  status text not null, problems jsonb, erp_problems jsonb, missing text, ai jsonb, edited jsonb,
  freight_order jsonb, pdf_url text, sent_task_id text, sent_at timestamptz,
  updated_at timestamptz not null default now(), result jsonb not null);
create table if not exists freight_bill_rows (
  bill_id bigint not null references freight_bills(id) on delete cascade, row_no int not null,
  cn_no text, cn_date text, lorry_no text, your_inv_no text, fo_no text, from_place text, to_place text,
  amount numeric, data jsonb not null, primary key (bill_id, row_no));
"""
TEXT = ("vendor", "vendor_gstin", "vendor_pan", "bill_no", "bill_date", "fo_no", "missing")
MONEY = ("sub_total", "other_charges", "grand_total")
ROW = ("cn_no", "cn_date", "lorry_no", "your_inv_no", "fo_no", "from", "to")
KEEP = {"saved_as", "uploaded_from", "sent_task_id", "sent_at", "status"}  # set by their own rule on update
_ready = False


def text(v):
    return None if v is None or v == "" else str(v)


def money(v):
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):  # an odd value stays in result/data, not in the numeric column
        return None


def bill_values(r, ip=None, sent=None):
    """The freight_bills columns of one upload (JSON columns as plain Python, wrapped by save)."""
    b = r.get("bill") or {}
    return {"saved_as": r["saved_as"], "file_name": r.get("file"), "uploaded_from": ip,
            **{f: text(b.get(f)) for f in TEXT}, **{f: money(b.get(f)) for f in MONEY},
            "status": "sent" if sent else "rejected" if r.get("review") == "rejected" else "error" if r.get("error")
                      else "query" if r.get("problems") else "correct",
            "problems": r.get("problems") or [], "erp_problems": r.get("erp_problems") or [], "ai": r.get("ai"),
            "edited": r.get("edited") or [], "freight_order": r.get("freight_order"), "pdf_url": r.get("pdf_url"),
            "sent_task_id": sent["id"] if sent else None,
            "sent_at": datetime.strptime(sent["sent_at"], "%Y-%m-%d %H:%M:%S").astimezone() if sent else None,
            "result": r}


def bill_rows(r):
    """(row_no, cn_no, cn_date, lorry_no, your_inv_no, fo_no, from_place, to_place, amount, data) per bill row."""
    return [(i, *(text(it.get(c)) for c in ROW), money(it.get("amount")), it)
            for i, it in enumerate((r.get("bill") or {}).get("items") or [])]


def public_url(key):
    base = setting("AWS_PUBLIC_URL") or setting("AWS_ENDPOINT_URL_S3")
    return f"{base.rstrip('/')}/{setting('AWS_S3_BUCKET')}/{quote(key)}"


def upload_pdf(path, stem):
    """uploads/<stem>.pdf -> bucket freight-bills/<stem>.pdf; returns its public link."""
    import boto3  # only the bucket needs it
    bucket = setting("AWS_S3_BUCKET")
    if not bucket:
        raise RuntimeError("AWS_S3_BUCKET is not set in .env")
    key = f"freight-bills/{stem}.pdf"
    from botocore.config import Config
    boto3.client("s3", endpoint_url=setting("AWS_ENDPOINT_URL_S3") or None, region_name=setting("AWS_REGION") or None,
                 aws_access_key_id=setting("AWS_ACCESS_KEY_ID") or None,
                 aws_secret_access_key=setting("AWS_SECRET_ACCESS_KEY") or None,
                 # runs under app.SEND_LOCK: fail in seconds, not boto's default minutes of retries
                 config=Config(connect_timeout=5, read_timeout=30, retries={"max_attempts": 2}),
                 ).upload_file(str(path), bucket, key, ExtraArgs={"ContentType": "application/pdf"})
    return public_url(key)


def connect():
    import psycopg2
    url = setting("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set in .env")
    return psycopg2.connect(url, connect_timeout=10)


def save(r, ip=None, sent=None):
    """Insert or update one upload (by saved_as) and replace its rows, in one transaction."""
    global _ready
    from psycopg2.extras import Json
    v = bill_values(r, ip, sent)
    for k in ("problems", "erp_problems", "ai", "edited", "freight_order", "result"):
        v[k] = Json(v[k])
    cols = list(v)
    sql = (f"insert into freight_bills ({', '.join(cols)}) values ({', '.join(f'%({c})s' for c in cols)}) "
           f"on conflict (saved_as) do update set {', '.join(f'{c} = excluded.{c}' for c in cols if c not in KEEP)}, "
           "uploaded_from = coalesce(freight_bills.uploaded_from, excluded.uploaded_from), "
           "sent_task_id = coalesce(excluded.sent_task_id, freight_bills.sent_task_id), "
           "sent_at = coalesce(excluded.sent_at, freight_bills.sent_at), "
           "status = case when freight_bills.sent_task_id is not null then 'sent' else excluded.status end, "
           "updated_at = now() returning id")
    c = connect()
    try:
        with c, c.cursor() as cur:  # commits on success, rolls back on any error
            if not _ready:
                cur.execute(SCHEMA)
            cur.execute(sql, v)
            bill_id = cur.fetchone()[0]
            cur.execute("delete from freight_bill_rows where bill_id = %s", (bill_id,))
            cur.executemany("insert into freight_bill_rows values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                            [(bill_id, *row[:-1], Json(row[-1])) for row in bill_rows(r)])
        _ready = True
    finally:
        c.close()
    return bill_id


LIST_COLS = ("id, saved_as, file_name, uploaded_at, uploaded_from, vendor, vendor_gstin, vendor_pan, bill_no, bill_date, "
             "fo_no, sub_total, other_charges, grand_total, status, problems, erp_problems, missing, ai, edited, "
             "freight_order, pdf_url, sent_task_id, sent_at, updated_at, result->>'error' as error")


def list_bills(page=1, size=50):
    """One page of saved bills, newest first, each with its rows (the History tab)."""
    global _ready
    from psycopg2.extras import RealDictCursor
    c = connect()
    try:
        with c, c.cursor(cursor_factory=RealDictCursor) as cur:
            if not _ready:
                cur.execute(SCHEMA)
            cur.execute("select count(*) as n from freight_bills")
            total = cur.fetchone()["n"]
            cur.execute(f"select {LIST_COLS}, coalesce((select json_agg(data order by row_no) from freight_bill_rows "
                        "where bill_id = b.id), '[]') as rows from freight_bills b "
                        "order by uploaded_at desc, id desc limit %s offset %s", (size, (page - 1) * size))
            bills = cur.fetchall()
        _ready = True
    finally:
        c.close()
    return {"total": total, "page": page, "size": size, "bills": bills}


if __name__ == "__main__":  # self-check on made-up data, no network: python store.py
    r = {"saved_as": "20261207-1_x", "file": "x.pdf", "problems": [],
         "bill": {"vendor": "A L", "bill_no": "12", "grand_total": 36240.0, "sub_total": "bad",
                  "items": [{"cn_no": "C1", "from": "HOWRAH", "to": "PUNE", "amount": 36240.0, "weight": "9"}]}}
    v = bill_values(r, "1.2.3.4")
    assert v["status"] == "correct" and v["grand_total"] == 36240.0 and v["sub_total"] is None and v["vendor_pan"] is None
    assert bill_values(r | {"problems": ["x"]})["status"] == "query" and bill_values(r | {"error": "E"})["status"] == "error"
    assert bill_values(r | {"review": "rejected", "problems": ["x"]})["status"] == "rejected"
    s = bill_values(r, sent={"id": "T:12", "sent_at": "2026-12-07 10:00:00"})
    assert s["status"] == "sent" and s["sent_at"].tzinfo and s["sent_task_id"] == "T:12"
    assert bill_rows(r) == [(0, "C1", None, None, None, None, "HOWRAH", "PUNE", 36240.0, r["bill"]["items"][0])]
    assert public_url("freight-bills/a b.pdf").endswith("/freight-bills/a%20b.pdf")
    json.dumps(v["result"])
    print("ok")
