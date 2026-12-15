# Freight invoice upload dashboard

Upload a scanned transporter bill (PDF with Laser's freight order or work order) and see what was read from it,
next to the scan, with a check of whether the bill agrees with the freight order.

## Run

Run it with the system Python 3.12. Windows Firewall allows that `python.exe` on the office network. It blocks
uv's own Python (`AppData\Roaming\uv\python\...`), so with `uv run` other PCs can't open the page.

```
cd "C:\Users\Laser AI Team\Desktop\ET_Dashboard\invoice"
& "C:\Users\Laser AI Team\AppData\Local\Programs\Python\Python312\python.exe" app.py
```

First time on a PC, install the packages for that Python:
`python -m pip install --user fastapi uvicorn rapidocr_onnxruntime opencv-python pymupdf pika anthropic boto3 psycopg2-binary`

Open http://localhost:8999 on this PC, or `http://<this-PC-IP>:8999` from the office network (this PC: 192.168.1.142).
There is no login. Keep the window open: closing it stops the dashboard.

To read one bill without the server:

```
python parse_invoices.py bill.pdf
```

## Deploy (server)

A push to `main` runs `.github/workflows/deploy.yml`, the same flow as `auto_ocr` and `tender-executive-automation`:
1. **Test:** the self-checks (`erp_task.py`, `store.py`, `ai_fill.py`) `test_app.py` (edits, send once) and `test_samples.py` on the sample bills.
2. **Build:** the `Dockerfile` image is pushed to `ghcr.io/laser-power-infra/invoice_v2` (`latest` and the short commit SHA).
3. **Deploy:** the self-hosted runner copies `docker-compose.yml` to `D:/invoice_v2`, pulls the image, restarts the
   `invoice-dashboard` container, then waits for `/api/health`.

On the server the page is `http://<server-IP>:6028`.
- **One-time setup:** put the `.env` (RabbitMQ, Claude, database, bucket) in `D:/invoice_v2/.env`. It is mounted read-only
  and never copied into the image. The deploy stops if it is missing.
- **Uploads:** they are kept in `D:/invoice_v2/uploads`, which survives redeploys.
- **Health:** `GET /api/health` returns `{"status": "ok", "uptime", "timestamp"}`, with `Access-Control-Allow-Origin: *`.
  Register that path in the master dashboard.

## How it works

1. **OCR:** each page is read with RapidOCR at 300 DPI, with rotation and skew corrected.
   If Windows Smart App Control blocks pymupdf, the page images are taken straight from the scanned PDF.
2. **Parsing (rules, no per-vendor templates):** fields are found by their labels ("Bill No", "Grand Total", "FO No"),
   the table by its column headings. The page titled "Freight Order" or "Work Order" is parsed as Laser's order.
3. **Review on the page:**
   - **Edit fields:** every value of the bill, its rows, the freight order and its rows can be corrected. Rows can be added.
     Saved values are tagged **edited**, and the checks run again on the server.
   - **Send to AI:** shown when OCR could not read a required field (vendor PAN, bill no, bill date, FO no,
     grand total, table rows). The bill page goes to Claude (`claude-opus-5-5`, same call as `auto_ocr`), which reads **only those fields**.
     A value is used only if it has the right shape (PAN, FO number, date) and the model was sure of it. Filled
     values are tagged **AI**: check them on the scan. Nothing goes to the AI unless this button is clicked.
   - Edits and AI values are saved in `uploads/<name>.json`. **Approve** sends that saved copy.
4. **Checks:** a bill counts as **correct** when
   - vendor PAN, bill no, bill date, FO no, grand total and table rows were all read, and
   - **FO no** on the bill equals the freight order's,
   - **rate**: the bill freight equals the FO rate (or a whole number of trips at it),
   - **totals**: rows plus other charges equal the grand total.

   These checks cover the money side. Names, dates, CN and lorry numbers are not cross-checked, so review them on the scan.
5. **Approve sends to the ERP worker** (`erp-automation`): the server builds the worker's freight task from the bill
   it read and publishes it to exchange `erp.tasks` with routing key `freight`. The broker routes it to the queue
   `erp.tasks.freight`, which the worker declares and binds. If no queue is bound yet, Approve shows an error and nothing is lost.
   - **SALE or ILTI** comes from the Laser invoice numbers on the bill: LP/LB/LE are sales, L1 are transfers.
   - **Transporter code** comes only from the SFG data API's `transporter_master`. It is matched by the bill's GSTIN,
     then PAN, then vendor name (letters and digits only). A match that gives several ERP codes, or none, is not sent.
   - **Not sent:** a bill the worker would refuse is not sent, and the page lists why. That covers ST or other charges,
     rows not adding up to the total, dates that aren't DD-MM-YYYY, and rows with no Laser invoice number.
   - **Sent once:** a sent bill is recorded in `uploads/<name>.task.json` and cannot be sent again, also not from a
     second upload of the same bill (same transporter code and bill number).
   - The worker's results go to its `erp.results.all` queue. They are not shown on this page yet.

## Database and bucket

Every upload is also saved to Postgres (`DATABASE_URL`, database `invoice_v2`), and its PDF goes to the S3 bucket
(Neon storage), the same way as `tender-executive-automation`. The tables are created on the first save.

- **`freight_bills`:** one row per upload, keyed by `saved_as` (the name in `uploads/`). It holds:
  - vendor, GSTIN, PAN, bill no and date, FO no, the totals;
  - `status`: `correct`, `query`, `error` or `sent`;
  - the problems, the ERP problems, the AI and edit details, and the freight order;
  - `pdf_url`: the public link to the PDF in the bucket, under `freight-bills/<saved_as>.pdf`;
  - `sent_task_id` and `sent_at`, once approved;
  - `result`: the full parsed JSON.
- **`freight_bill_rows`:** one row per consignment row (CN, lorry, Laser invoice no, from, to, amount, and the whole row as JSON).

A bill is written on upload and updated after **Edit fields**, **Send to AI** and **Approve**. If the bucket or the database
is down, the page shows "Not saved to the database", the terminal logs why, and the upload, edit or approve still works.
`uploads/` stays the local copy, and a missing PDF upload is tried again on the next save.

## Settings (environment variables)

| Variable | What it is |
|---|---|
| `RABBITMQ_URL` (or `MQ_URL`) | RabbitMQ the ERP worker listens to, e.g. `amqp://user:password@<host>:5672/%2F`. Needed for Approve. Read from the environment, or from `.env` in this folder (not in git). |
| `ERP_DATA_URL` | SFG data API, default `http://192.168.1.190:8090` |
| `DATABASE_URL` | Postgres for the bills, e.g. `postgresql://user:password@192.168.1.190:5432/invoice_v2` |
| `AWS_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | Bucket for the PDFs. `AWS_PUBLIC_URL` (optional) replaces the endpoint in the saved link. |
| `CLAUDE_API_KEY` (or `ANTHROPIC_API_KEY`) | For the AI fallback. Read from the environment or `.env`. Without it, missing fields stay "not read". |

## Files

| File | What it is |
|---|---|
| `parse_invoices.py` | OCR, parsing and checks (`parse_pdf`, `match_check`, `reasons`) |
| `app.py` | FastAPI server: `GET /` page, `POST /api/parse` (raw PDF body), `POST /api/edit`, `POST /api/ai`, `POST /api/approve`, `POST /api/reject` (body `{"rejected": true/false}`, saved), `GET /api/bills?page=&size=` (History tab: saved bills from the database, 50 a page by default), `GET /api/health` |
| `ai_fill.py` | AI fallback for fields OCR missed. Self-check: `uv run ai_fill.py` |
| `store.py` | Upload → Postgres tables + PDF → bucket. Self-check: `python store.py` |
| `erp_task.py` | Bill → ERP worker freight task → RabbitMQ. Self-check: `uv run erp_task.py` |
| `test_samples.py` | Parser tests on `samples/*.pdf`: `uv run --with pytest --with httpx pytest` (about 30 s, runs `test_app.py` too) |
| `test_app.py` | Server rules without network: edited money must be a number; a bill is sent once, even if uploaded twice |
| `static/index.html` | Upload page: drop PDFs, see results, "Show invoice" side by side, download JSON |
| `uploads/` | Created on first upload, not in git: every uploaded PDF, its parsed JSON, and `log.csv` (correct yes/no and why) |

## Limits

- One bill is read at a time, about 15–20 s each; more uploads wait in line.
- OCR uses at most 2 CPU cores (`OCR_THREADS` in `parse_invoices.py`, `cpus: "2"` in `docker-compose.yml`).
  Before, each read used every core (about 1200% CPU on a 16-core PC) for the same speed.
- OCR does not read handwriting. If the FO number is only written in pen (often at the top), it shows as "not read":
  use **Send to AI**, which is asked to read handwritten FO numbers, or type it in with **Edit fields**.
- Uploaded PDFs are kept in `uploads/` and never deleted automatically.
