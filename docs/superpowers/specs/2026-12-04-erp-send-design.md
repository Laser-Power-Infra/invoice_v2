# Send to ERP: database, editing, queue and worker webhook

Date: 2026-12-04. Touches two codebases: `invoice_v2` (dashboard) and `erp-automation` (Rust freight worker).

## Intent

The freight bill desk ends at a human "Approve" today and keeps nothing. The goal is the whole loop:

scan, review and correct, **Send to ERP**, worker saves a draft in the ERP, dashboard shows it, someone approves it in the ERP.

Each bill's progress is visible on the dashboard. Data entry is automated, and a human stays the gate.

## Goals
- Bills, their read values and edits are kept in PostgreSQL (database `invoice`) and survive reloads and restarts.
- Reviewer can correct any value the worker needs, on the page, before sending.
- **Send to ERP** replaces Approve. It works on one bill (in the sheet) and on many (tick rows, then "Send N to ERP").
- Sent bills go to RabbitMQ as the task JSON the freight worker already accepts.
- The worker reports back by **webhook** to the dashboard (not the results queue): `working` when it picks a bill up, then the final outcome.
- Status per bill on the board: To review, Rejected (by us), Queued, Working, Draft saved in ERP, ERP rejected, Invalid, Error, Approved in ERP.
- "Approved in ERP" is marked by hand on the dashboard (nothing can see the ERP approval yet).

## Non-goals
- Login and user accounts: the office LAN tool stays open.
- The process that runs after ERP approval: it does not exist yet.
- Reading ERP approval automatically.
- Fixing the OCR vendor-name spaces (user: leave it).
- The AI fallback layer.
- Migration files: SQLModel `create_all` only.
- Uploading the worker's screenshot: the webhook carries its local Windows path, shown as text.

## Anti-goals
- A bill reaching the ERP that nobody looked at.
- Losing a worker result, or entering one bill twice in the ERP because of a lost result.
- Changing the OCR (layer 1) logic. Only its output is stored and edited.

## Constraints
- **Freight task contract (fixed by the worker, `erp-automation/src/freight.rs:38-95`).** Every field is required:
  - `id`, `tnature` (SALE|ILTI), `transporter` (ERP code), `bill_no`, `bill_date` (DD-MM-YYYY), `total_net_payable`.
  - `lines[]`, each with `vouchers` (at least one matches `L…-digits`), `cn_date` (DD-MM-YYYY), `vehicle`, `fo_no` (may be empty), `freight`.
  - The line freights must add up to `total_net_payable` within 0.5.
  - The worker cannot enter ST or other charges.
- **RabbitMQ topology (fixed by the worker, `src/queue.rs`):**
  - Topic exchange `erp.tasks`, durable, routing key `freight`.
  - Queue `erp.tasks.freight`: quorum, `x-expires` 7 days, `x-delivery-limit` -1.
  - Publisher confirms, `delivery_mode` 2, `message_id` = task id.
  - The dashboard declares the same queue with **identical** args, so tasks wait even before a worker starts. Different args cause PRECONDITION_FAILED.
- **Infra:** postgres:17 and rabbitmq:4 from `D:\laser\infrastructure\docker-compose.yml`. Other apps connect at `localhost:5432` / `5672`.
- **Dashboard stack:** FastAPI, uv, single static `index.html` with no build. Light stack.
- **Worker:** Windows tray app. Settings in `%APPDATA%\ErpWorker\config.toml`, secrets in Windows Credential Manager (`config::secret` / `set_secret`). Settings screen in `src/ui/settings.html` and `src/ui.rs:150-185`.

## Approaches considered (webhook failure handling)

The user chose a webhook over the results queue. The question was what happens when the dashboard is down when a result is ready.

1. Worker retries the webhook until it succeeds.
2. Webhook, with the results queue as a backup that the dashboard drains on start.
3. Webhook only, no retry.

**Picked: 1, plus a pending-result file.** The worker writes the result to disk before acking the task, then retries the POST until it gets a 2xx.
- Nothing is lost, even across a worker restart, and a bill is never entered twice.
- Option 2 means maintaining two paths. Option 3 loses results.

## Design

### Data the dashboard fills that the scan cannot (user decision)

**Transporter code:** a table maps vendor PAN to ERP code.
- No entry: the task carries `transporter: "DUMMY"` and the bill is flagged "Transporter code not mapped".
- The sheet has an input for the code. Saving it stores the PAN → code entry, so later bills from that vendor fill in automatically.

**tnature:** defaults to `SALE`, flagged "SALE assumed", with a SALE/ILTI picker in the sheet.
- The rule for SALE vs ILTI is still unknown. Replace the default once it is known.

Dummy values are allowed to go out. The worker's dry-run default and its ERP-side checks catch them.

### Mapping a read bill to a task
| Task | From the bill (edited value wins over read value) |
|---|---|
| `id` | `inv-<bill row id>` |
| `transporter` | PAN map, else `DUMMY` |
| `tnature` | picked, else `SALE` |
| `bill_no` | `bill.bill_no` |
| `bill_date` | `bill.bill_date`, `/` and `.` replaced by `-` |
| `total_net_payable` | `bill.grand_total` |
| `lines[i].vouchers` | `[item.your_inv_no, item.cn_no]`, blanks dropped |
| `lines[i].cn_date` | `item.cn_date`, normalised as above |
| `lines[i].vehicle` | `item.lorry_no` |
| `lines[i].fo_no` | `item.fo_no` or `bill.fo_no` or `""` |
| `lines[i].freight` | `item.amount` |

**Pre-send check.** The dashboard runs the worker's own validation, ported to Python in a few lines.
- Checks: date formats, at least one voucher per line, the freight sum against the total, and `other_charges` empty or 0.
- A bill that fails cannot be sent, and the sheet shows the reasons.
- This saves a round trip that would only come back `invalid`.

### Database (SQLModel, `DATABASE_URL`, driver psycopg)
- **`bill` table:**
  - Identity and file: `id` serial, `file_name`, `pdf_path` (under `uploads/`), `uploaded_at`.
  - Content: `parsed` JSONB (the full parse result, untouched), `edits` JSONB (only the changed fields, same shape), `transporter_code`, `tnature`.
  - Progress: `status`, `status_message`, `worker`, `screenshot`, `sent_at`, `updated_at`.
- **`transporter` table:** `pan` primary key, `code`, `name`.
- **`bill_event` table:** `id`, `bill_id`, `at`, `status`, `message`. This is the status history shown in the sheet.
- **Startup:** `create_all`. The `invoice` database is created once by hand (README line).

### Dashboard API (FastAPI, `app.py`)
- `POST /api/parse?name=`: as today, and it now saves a `bill` row and returns it with its `id`.
- `GET /api/bills`: the board loads it on page load, then polls every 5 s while any bill is Queued or Working.
- `PATCH /api/bills/{id}`: saves edits, `transporter_code` and `tnature`.
  - Re-runs `parse_invoices.match_check` and `reasons` on the edited values (functions called, not changed).
  - Stores a newly given transporter code in the PAN map.
- `POST /api/bills/send` `{ids:[...]}`: for each bill it builds the task, runs the pre-send check, publishes, then sets status `queued`.
  - Returns per-bill ok or the reasons it failed.
  - Publishing uses pika `BlockingConnection` with `MQ_URL` (same as tender-automation), in a threadpool, one connection per request.
- `POST /api/bills/{id}/reject`, and `/approve-erp` for the manual "Approved in ERP" mark. Each records an event.
- `POST /api/erp/webhook`: called by the worker.
  - Requires header `Authorization: Bearer <WEBHOOK_SECRET>`, checked with `secrets.compare_digest`.
  - Body is the worker's existing result JSON plus `status: "working"` for pick-up.
  - Finds the bill by `id`, sets its status, and appends an event.
  - Idempotent: a repeated identical result is harmless.
  - An unknown id returns 404, which the worker treats as delivered and logs.

### Status mapping (worker to board)
| Worker status | Board label |
|---|---|
| `working` | Working |
| `tagged` | Draft saved in ERP |
| `dry_run` | Dry run: checked, not saved |
| `rejected` | ERP rejected |
| `invalid` | Invalid |
| `error` | Error |

The worker's `message` is shown beside the status.

From ERP rejected, Invalid or Error the bill can be edited and sent again under the same id.

### Worker (Rust)
- **Settings:** new "Dashboard URL" field, e.g. `http://192.168.x.x:8999`, stored in `config.toml`. New "Webhook secret" stored in Credential Manager.
- **On pick-up:** one best-effort POST of `{id, process, worker, status:"working"}` with a 5 s timeout and no retry.
- **On finish:** `handle()` builds the result as today, then:
  1. Write `%APPDATA%\ErpWorker\pending\<safe id>.json`.
  2. Ack the task.
  3. POST the result, retrying every 15 s until a 2xx or a 404. Tray status meanwhile: "Dashboard not reachable".
  4. Delete the file.
- **On worker start:** send every file in `pending\` first, with the same retry rules.
- **Removed:** the results-queue publish and the `erp.results` / `erp.results.all` declarations, plus the `result_exchange` setting.
- **HTTP client:** plain `std::net::TcpStream` HTTP/1.1 POST. LAN, `http://` only, so no new crate (builder's call to switch to `ureq` if TLS is ever needed).

### UI (`static/index.html`, Dispatch Board look kept)
- **Gate bar:** "Send to ERP" (primary) and Reject. When the pre-send check fails, Send is disabled and the reasons are listed.
- **Editing:** values in the title-block grid and item rows become inputs on click or Enter, saved on blur via PATCH. Edited values get a small "edited" mark, and the original read value shows on hover. Transporter code and SALE/ILTI inputs sit at the top of the sheet.
- **Batch:** checkbox column. A select-all box ticks only sendable bills. A sticky "Send N to ERP" bar appears when any box is ticked. Failed sends stay ticked, with their reason.
- **Status:** status flaps show the new statuses. Each bill's event history is listed in the sheet.
- **Tallies:** In queue / To review / Approved / Rejected become To review, Sent (queued, working), In ERP (draft saved), Needs attention (ERP rejected, invalid, error), Approved in ERP.

### Config (dashboard env)
`DATABASE_URL`, `MQ_URL`, `WEBHOOK_SECRET`. Read with `os.environ`, and with no `.env` loader unless one is already used.

### Safety calls (author's calls, after builder check)
- **Attempt in the id.**
  - The task id is `inv-<bill id>-<attempt>`, and `attempt` goes up on every send.
  - The webhook ignores, but still logs as an event, any result whose attempt is not the bill's current one.
  - A late `working` post never overwrites a final status of the same attempt.
- **Crash window on the worker.**
  - Before ERP entry the worker writes `pending\<id>.started`.
  - If a task arrives whose `.started` marker exists but no result was sent, the worker does not enter it again. It reports `error` with "may already be in the ERP: check before sending again".
  - The marker is deleted once the result is delivered.
- **Resend.**
  - From Error, ERP rejected, Invalid or Dry run, Send asks for confirmation. On Error it warns "may already be in the ERP".
  - Queued or Working for more than 30 min shows "Stuck?" with a Send again action. Same confirmation, next attempt.
- **Duplicate upload.** A bill with the same PAN plus `bill_no` as another bill already sent cannot be sent. Shown as "Already sent as bill #N".
- **Worker blocking.** The webhook retry runs inline and blocks the worker. While the dashboard is down no new ERP entry starts. That is acceptable: nobody could see the results anyway.
- **When `working` is sent.** Posted only after `erp::session` succeeds, so the board doesn't flap when the ERP is unreachable.
- **Allowed actions by state:**

| State | Actions |
|---|---|
| To review | Edit, Send, Reject |
| Rejected (by us) | Undo, which returns it to review |
| Queued, Working | None, except Send again once stuck |
| Dry run, ERP rejected, Invalid, Error | Edit, Send again (confirm), Reject |
| Draft saved in ERP | Mark approved in ERP only |
| Approved in ERP | Final |

  - Dry run counts under "Needs attention" in the tallies, labelled "Dry run".
- **Old files.** `log()`, `uploads/` and `log.csv` stay as they are. Old parses are not imported.

## Open (user decides before planning)
- **What must happen before Send.** Three options:
  1. Clean bills can be batch-sent; flagged bills are sent one at a time with "Send anyway" (author's pick).
  2. Every bill must be opened first.
  3. Flags block sending.
- **Status:** design not yet approved. No code written.

## Left to the builder
- Exact markup and animation of the edit inputs and the batch bar, within the existing tokens and motion rules (≤250 ms, reduced-motion path).
- Poll interval tuning.
- Whether `bill_event` rows need pruning (no, at this volume).
