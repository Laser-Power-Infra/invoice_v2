"""Invoice upload dashboard: drop a bill PDF in the page, see what the parser read.
    python app.py   -> http://<this-PC-IP>:8999 (office network, no login, like sheet-data-automation's upload page)
"""
import csv, json, logging, os, re, tempfile, threading, time
from datetime import datetime, timezone
from pathlib import Path
import uvicorn
from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
import ai_fill
import erp_task
import parse_invoices
import store
from parse_invoices import reasons

MAX_BYTES = 20 * 1024 * 1024
ONE_AT_A_TIME = threading.Lock()  # OCR takes ~16 s and a lot of memory; parallel parses ran slower on this PC
LOGS = Path(__file__).parent / "uploads"
LOG_CSV, LOG_LOCK = LOGS / "log.csv", threading.Lock()
SEND_LOCK = threading.Lock()  # a double click must not publish the same bill twice
app = FastAPI(title="invoice-dashboard")
START = time.monotonic()  # /api/health uptime
say = logging.getLogger("uvicorn.error")  # lines appear in the server window next to uvicorn's own


@app.exception_handler(Exception)
async def crashed(request: Request, e: Exception):
    """Any unexpected error: full traceback in the terminal, a readable JSON error for the page (not a bare 500)."""
    say.exception("%s %s failed", request.method, request.url.path)
    return JSONResponse({"error": f"Server error: {type(e).__name__}: {e}"}, status_code=500)


def erp_check(r):
    """What would stop Approve, shown on the page before anyone clicks it (same rules as /api/approve)."""
    if r.get("error"):
        return
    try:
        r["erp_problems"] = erp_task.build(r)[1]
    except Exception as e:  # never let the preview break an upload
        r["erp_problems"] = [f"could not check the ERP rules: {type(e).__name__}: {e}"]


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html", media_type="text/html")


@app.get("/api/health")
def health():
    """Master dashboard contract (same as the Next.js apps): cheap, no DB or queue calls."""
    return JSONResponse({"status": "ok", "uptime": round(time.monotonic() - START, 1),
                         "timestamp": datetime.now(timezone.utc).isoformat()},
                        headers={"Access-Control-Allow-Origin": "*", "Cache-Control": "no-store"})


@app.post("/api/parse")
async def parse(request: Request, name: str = "upload.pdf"):
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:  # refuse before reading it into memory
        return JSONResponse({"error": "PDF is larger than 20 MB."}, status_code=413)
    data = await request.body()  # raw PDF bytes, so python-multipart is not needed
    if len(data) > MAX_BYTES:
        return JSONResponse({"error": "PDF is larger than 20 MB."}, status_code=413)
    if not data.startswith(b"%PDF"):
        return JSONResponse({"error": "This file is not a PDF."}, status_code=422)
    return await run_in_threadpool(work, Path(name).name, data, request.client.host if request.client else "")


def work(name, data, ip):
    fd, tmp = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        with ONE_AT_A_TIME:
            r = parse_invoices.parse_pdf(Path(tmp))
        r["file"] = name
        r["problems"] = reasons(r)  # empty list = correct
        erp_check(r)
    except Exception as e:  # unreadable or odd PDF: tell the page, keep serving
        say.exception("parse %s failed", name)
        r = {"file": name, "error": f"{type(e).__name__}: {e}", "problems": ["error"]}
    finally:
        os.unlink(tmp)
    try:
        log(r, data, ip)
    except OSError as e:  # disk full or locked log.csv: still give the page its result
        say.error("upload log failed for %s: %s", name, e)
    if not r.get("error"):
        say.info("parse %s: %s%s", name, "correct" if not r["problems"] else "query: " + "; ".join(r["problems"]),
                 f" | ERP would refuse: {'; '.join(r['erp_problems'])}" if r.get("erp_problems") else "")
    return JSONResponse(r, status_code=422) if r.get("error") else r


@app.post("/api/approve")
async def approve(saved_as: str):
    return await run_in_threadpool(send, Path(saved_as).name)  # .name: no paths outside uploads/


@app.post("/api/edit")
async def edit(saved_as: str, request: Request):
    try:
        changes = await request.json()  # {"bill.bill_no": "...", "bill.items.0.amount": "12000", ...}
    except ValueError:
        return JSONResponse({"error": "The page sent something that is not JSON; reload the page and try again."}, status_code=422)
    return await run_in_threadpool(change, "edit", Path(saved_as).name, lambda r: apply_edits(r, changes))


@app.post("/api/ai")
async def ai(saved_as: str):
    stem = Path(saved_as).name
    no = ai_refusal(stem)
    if no:
        return refuse("ai", stem, *no)
    # Claude can take minutes: ask outside SEND_LOCK so other bills' edits and approvals don't wait, then merge under it
    info, ans = await run_in_threadpool(ai_fill.ask_missing, LOGS / f"{stem}.pdf", json.loads((LOGS / f"{stem}.json").read_text("utf-8")))
    return await run_in_threadpool(change, "ai", stem, lambda r: ai_fill.fill(r, info, ans))


@app.post("/api/reject")
async def reject(saved_as: str, request: Request):
    try:
        on = bool((await request.json()).get("rejected"))  # {"rejected": true} rejects, false undoes it
    except (ValueError, AttributeError):
        return JSONResponse({"error": "The page sent something that is not JSON; reload the page and try again."}, status_code=422)
    def mark(r):  # kept in the upload's JSON, so a later edit keeps it; the database status follows it
        if on:
            r["review"] = "rejected"
        else:
            r.pop("review", None)
    return await run_in_threadpool(change, "reject", Path(saved_as).name, mark)


@app.get("/api/bills")
async def bills(page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=200)):
    """History tab: saved bills from the database, newest first, one page at a time."""
    return await run_in_threadpool(store.list_bills, page, size)


MONEY = parse_invoices.NUMERIC | {"sub_total", "other_charges", "grand_total"}


NUMBER = r"[\d,]+(?:\.\d+)?"  # '1,20,000.50'; not '12k' or '44000 + 100', which num() would misread


def apply_edits(r, changes):
    """Write the reviewer's values into r. Paths: bill.<field>, bill.items.<i>.<col>, same under freight_order.
    Row index len(items) adds a row. Returns an error text, or None."""
    if not isinstance(changes, dict) or not changes:
        return "nothing to save"
    for path, v in changes.items():
        part = str(path).split(".")
        top = r.get(part[0]) if part[0] in ("bill", "freight_order") else None
        if top is None or part[-1] in ("missing", "type") or len(part) not in (2, 4) or (len(part) == 4) != (part[1] == "items"):
            return f"field {path!r} cannot be edited"
        if len(part) == 4:
            items = top.setdefault("items", [])
            if not part[2].isdigit() or int(part[2]) > len(items):
                return f"row {part[2]!r} does not exist"
            if int(part[2]) == len(items):
                items.append({})
            top = items[int(part[2])]
        v = str(v if v is not None else "").strip()
        if v and part[-1] in MONEY and not re.fullmatch(NUMBER, v):
            return f"{path}: {v!r} is not a number"
        top[part[-1]] = None if not v else float(v.replace(",", "")) if part[-1] in MONEY else v
        if path not in r.setdefault("edited", []):
            r["edited"].append(path)


def ai_refusal(stem):
    """Why Send to AI can't run for this upload, as (message, status), or None. Checked before the slow call."""
    src = LOGS / f"{stem}.json"
    if not stem or not src.exists():
        return "Upload not found on the server; upload the PDF again.", 404
    if (LOGS / f"{stem}.task.json").exists():
        return "Already sent to the ERP worker; it can no longer be changed.", 409
    if not ai_fill.wanted(json.loads(src.read_text("utf-8")).get("bill")):
        return "every required field is already read", 422
    if not ai_fill.api_key():
        return "The AI is not set up on the server: no CLAUDE_API_KEY in .env.", 422
    if not (LOGS / f"{stem}.pdf").exists():
        return "The scan of this upload is no longer on the server; upload the PDF again.", 422
    return None  # an AI failure later is in r["ai"]["error"] and shown on the page


def refuse(action, stem, msg, status):
    say.warning("%s %s: refused (%s): %s", action, stem, status, msg)
    return JSONResponse({"error": msg}, status_code=status)


def change(action, stem, fn):
    """Load an upload, change it with fn(r) (returns an error text or None), recheck, save. Not after it is sent."""
    src, done = LOGS / f"{stem}.json", LOGS / f"{stem}.task.json"
    if not stem or not src.exists():
        return refuse(action, stem, "Upload not found on the server; upload the PDF again.", 404)
    with SEND_LOCK:  # an edit must not land while the same bill is being sent
        if done.exists():
            return refuse(action, stem, "Already sent to the ERP worker; it can no longer be changed.", 409)
        r = json.loads(src.read_text("utf-8"))
        err = fn(r)
        if err:
            return refuse(action, stem, err, 422)
        recheck(r)
        persist(action, r)
        src.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    ai = r.get("ai") or {}
    detail = (f"AI error: {ai['error']}" if ai.get("error") else
              f"AI filled {ai.get('fields') or 'nothing'}, unsure of {ai.get('uncertain') or 'nothing'}") if action == "ai" \
        else ("rejected" if r.get("review") else "reject undone") if action == "reject" else f"edited {r.get('edited')}"
    say.info("%s %s: %s | now %s%s", action, stem, detail, "correct" if not r["problems"] else "query: " + "; ".join(r["problems"]),
             f" | ERP would refuse: {'; '.join(r['erp_problems'])}" if r.get("erp_problems") else "")
    return r


def recheck(r):
    """After an edit or an AI fill: missing fields, the freight-order checks and the problems again."""
    bill, fo = r.get("bill"), r.get("freight_order")
    if bill:
        bill["missing"] = parse_invoices.missing(bill)
        if fo:
            r["match"] = parse_invoices.match_check(bill, fo)
    r["problems"] = reasons(r)
    erp_check(r)


def send(stem):
    """Approved bill -> freight task on RabbitMQ. uploads/<stem>.task.json records it and stops a second send."""
    src, done = LOGS / f"{stem}.json", LOGS / f"{stem}.task.json"
    if not stem or not src.exists():
        return refuse("approve", stem, "Upload not found on the server; upload the PDF again.", 404)
    with SEND_LOCK:
        if done.exists():
            say.info("approve %s: already sent earlier, not sent again", stem)
            return JSONResponse({"error": "Already sent to the ERP worker.", **json.loads(done.read_text("utf-8"))}, status_code=409)
        r = json.loads(src.read_text("utf-8"))
        if r.get("review") == "rejected":
            return refuse("approve", stem, "This bill was rejected; undo the reject before approving it.", 409)
        task, problems = erp_task.build(r)
        if problems:
            say.warning("approve %s: NOT SENT, %d problem(s):\n    - %s", stem, len(problems), "\n    - ".join(problems))
            return JSONResponse({"error": "Not sent to the ERP worker", "problems": problems, "task": task}, status_code=422)
        for p in LOGS.glob("*.task.json"):  # the same bill uploaded twice gets a second upload name
            old = json.loads(p.read_text("utf-8"))
            if old.get("id") == task["id"]:
                say.warning("approve %s: NOT SENT, bill %s was already sent from %s", stem, task["id"], p.name)
                return JSONResponse({"error": f"This bill was already sent to the ERP worker from upload "
                                              f"{p.name.removesuffix('.task.json')}.", **old}, status_code=409)
        try:
            erp_task.publish(task)
        except Exception as e:  # broker down, wrong MQ_URL, pika missing: nothing was sent, the user can retry
            say.error("approve %s: NOT SENT, queue not reachable: %s: %s", stem, type(e).__name__, e)
            return JSONResponse({"error": f"ERP queue not reachable, nothing was sent; try again: {type(e).__name__}: {e}"}, status_code=503)
        sent = {"id": task["id"], "sent_at": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "task": task}
        done.write_text(json.dumps(sent, indent=2, ensure_ascii=False), encoding="utf-8")
        persist("approve", r, sent=sent)  # the task is already on the queue: a database error is only logged
    say.info("approve %s: SENT task %s (%d row(s), total %.2f)", stem, task["id"], len(task["lines"]), task["total_net_payable"])
    return sent


def persist(action, r, ip=None, sent=None):
    """Bucket + database copy of an upload. A failure is logged and shown on the page; it never stops
    the upload, the edit or the approve (uploads/ stays the local copy)."""
    r.pop("store_error", None)
    stem, errors = r["saved_as"], []
    pdf = LOGS / f"{stem}.pdf"
    if not r.get("pdf_url") and pdf.exists():  # tried again on every save until it works
        try:
            r["pdf_url"] = store.upload_pdf(pdf, stem)
        except Exception as e:
            errors.append(f"bucket: {type(e).__name__}: {e}")
    try:
        store.save(r, ip, sent)
    except Exception as e:
        errors.append(f"database: {type(e).__name__}: {e}")
    if errors:
        r["store_error"] = "; ".join(errors)
        say.error("%s %s: not saved: %s", action, stem, r["store_error"])


def log(r, data, ip):
    """Keep every upload: the PDF, its parsed JSON, and one line in uploads/log.csv (correct or what was wrong)."""
    now = datetime.now()
    stem = f"{now:%Y%m%d-%H%M%S}_{re.sub(r'[^\w.\- ]', '_', Path(r['file']).stem)[:80]}"  # Windows-safe name
    r["saved_as"] = stem  # the page approves by this name, so /api/approve sends what the server read, not the browser
    LOGS.mkdir(exist_ok=True)
    (LOGS / f"{stem}.pdf").write_bytes(data)
    persist("parse", r, ip)
    (LOGS / f"{stem}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    b, fo = r.get("bill") or {}, r.get("freight_order") or {}
    row = [f"{now:%Y-%m-%d %H:%M:%S}", ip, r["file"], b.get("vendor"), b.get("bill_no"), b.get("bill_date"),
           b.get("fo_no"), fo.get("fo_no"), b.get("grand_total"), "yes" if not r["problems"] else "no",
           "; ".join(r["problems"]), r.get("error"), stem]
    new = not LOG_CSV.exists()
    with LOG_LOCK, open(LOG_CSV, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "uploaded_from", "file", "vendor", "bill_no", "bill_date", "fo_no_bill", "fo_no_fo",
                        "grand_total", "correct", "problems", "error", "saved_as"])
        w.writerow(row)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8999)
