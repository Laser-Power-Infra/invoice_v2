---
version: 1
slug: "static-index-html"
primary_target: "static/index.html"
related_targets: []
---

# Surface: invoice desk (static/index.html)

Scope: the only page. Mode: Operate. Users: logistics uploads and checks; accounts reviews flagged bills. Task: drop bill PDFs, watch them queue and read (15-20 s each, one at a time), see which pass FO / Rate / Totals, open one to compare read fields with the scan, download JSON. Batches 1-50. Constraints: one static file, no build step, no CDN (office LAN), API `POST /api/parse?name=` unchanged; RabbitMQ queue and history DB come later, so the board must already read as a queue.

## Direction contract

THESIS: The upload page is a dispatch board. Every bill is a departure row whose status flaps QUEUED, READING, CLEARED or QUERY. It refuses the card-per-upload feed and the admin template with a side drawer.

OWN-WORLD: Board black #121417 ground, flap tiles #1c2024 with a 1px horizontal split, off-white flap ink #efece4, amber #f2b632 for in motion, green #3fb37f cleared, red #e5533d query. Condensed caps for codes and status, system sans for prose, tabular numerals everywhere money or numbers sit. The scan is the only full-colour plate, framed and dimmed by the board. Raises: state as marks in fixed cells (timetable); selected row lifts, the rest dims (title wall); no ornament, rank by size/weight/case (specimen); pending is a mid-turn flap, never a spinner (manual).

STORY: The user sees the board fill as they drop files, watches each row flap through its states, trusts green rows, opens red rows to see exactly which check failed and why, compares fields with the scan, downloads JSON.

FIRST VIEWPORT: Header strip: "Laser Power & Infra" wordmark in caps, board title "Freight bill desk", live counters (in queue, cleared, query). Under it the gate: a full-width drop band. Then the board table: columns No., Bill file, Vendor, Bill no, FO no, Amount, FO, Rate, Totals, Status. Empty board shows ghost rows with "Drop transporter bills to start". Selecting a row opens the sheet below the row inline (not a modal): verdict line, reasons, bill fields, FO fields, row tables, scan plate on the right.

FORM: Split-flap dispatch board, position 4 of my grounded list (1 e-way bill form, 2 green-bar printout, 3 container markings, 4 dispatch board, 5 payment voucher, 6 cable drum tag, 7 gate pass register). Seed key f496327f, re-roll 1. Signature interaction: status cells flip like split-flap tiles on each state change (rotateX two-half flip, 260 ms, reduced-motion swaps instantly). Motion grammar: state changes only, 150-260 ms exponential ease-out.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
