"""UI stress test: very long unbroken values. Serves static/index.html with a mocked /api/parse (synthetic data).
uv run --no-project --with playwright python .impeccable/longtext.py"""
import json, asyncio
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".impeccable/review"
html = (ROOT / "static/index.html").read_text(encoding="utf-8")
L = "SHREEMAHALAXMITRANSPORTANDLOGISTICSCORPORATIONOFINDIAPRIVATELIMITEDHOWRAHBRANCHOFFICE"
long_ = {"bill": {"vendor": L, "vendor_gstin": "19ABCPG1234K1Z5" * 4, "vendor_pan": "ABCPG1234K", "buyer_gstin": "19AAACL4776D1ZQ",
         "bill_no": "SMTL/HWH/2026-27/INV/" + "0" * 40 + "418", "bill_date": "14/11/2026", "fo_no": "FO26N-00142" + "9" * 30,
         "items": [{"cn_no": "KOL/" + "7" * 50, "cn_date": "09/11/2026", "lorry_no": "WB11D4472" * 5, "from": "HOWRAH" * 8,
                    "to": "KHARAGPURINDUSTRIALESTATEWAREHOUSENUMBERSEVENTEEN", "your_inv_no": "LP26Y-03118" * 4, "weight": 18.5,
                    "rate": 4650000000.0, "amount": 99999999999.99, "fo_no": "FO26N-00142", "particulars": "COPPERCABLEDRUMS" * 6}] * 3,
         "sub_total": 99999999999.99, "other_charges": 1234567.89, "grand_total": 999999999999.99,
         "amount_in_words": "NinetyNineThousandNineHundredNinetyNineCroreNinetyNineLakhNinetyNineThousandNineHundredNinetyNineOnly", "missing": None},
         "freight_order": {"fo_no": "FO26N-00142", "fo_date": "07-NOV-26", "transporter": L, "ref_no": "REF" + "1" * 60, "ref_date": None,
         "currency": "INR", "items": [{"sr": 1.0, "order_no": "10", "from": "HOWRAH" * 6, "to": "KHARAGPUR" * 6, "valid_from": "07/11/2026",
         "valid_to": "30/11/2026", "rate": 46500.0, "qty": 1.0, "value": 46500.0}], "rate_basis": "Fixed", "carriage_regn": "NONUNION" * 8,
         "carriage_type": None, "remark": "DELIVERYTOBEMADEBEFORE" * 10},
         "match": {"fo_no_match": False, "rate_match": False, "bill_freight": 99999999999.99, "fo_rates": [46500.0] * 6, "totals_add_up": False},
         "problems": ["fo_no_match", "rate_match", "totals_add_up", "missing vendor_pan"]}
err = {"file": "x", "error": "ValueError: " + "no JPEG page images found; this PDF needs pymupdf" * 3 + "/" + "a" * 120, "problems": ["error"]}
NAMES = ["TRANSPORTER_BILL_" + "SHREEMAHALAXMI" * 7 + ".pdf", "short.pdf"]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        for theme in ("dark", "light"):
            for name, vp in (("desktop", {"width": 1440, "height": 1000}), ("laptop", {"width": 1280, "height": 800}),
                             ("mobile", {"width": 390, "height": 844})):
                pg = await b.new_page(viewport=vp)
                plan = iter([long_, err])
                await pg.route("**/api/parse*", lambda r: r.fulfill(json=next(plan)))
                await pg.route("http://desk.test/", lambda r: r.fulfill(body=html, content_type="text/html"))
                await pg.goto("http://desk.test/")
                await pg.evaluate(f"localStorage.setItem('theme','{theme}')"); await pg.reload()
                files = [{"name": n, "mimeType": "application/pdf", "buffer": (ROOT / "samples/sample-correct.pdf").read_bytes()} for n in NAMES]
                await pg.set_input_files("input[type=file]", files)
                await pg.wait_for_timeout(1500)
                await pg.locator("tr.row").nth(0).click(); await pg.wait_for_timeout(600)
                # every element whose right edge passes its nearest clipping/scrolling ancestor, or the viewport
                bad = await pg.evaluate("""() => {
                  const out = [];
                  for (const e of document.querySelectorAll('main *, header *')) {
                    if (e.closest('.leaf') || e.tagName === 'svg' || e.closest('svg')) continue;
                    const r = e.getBoundingClientRect(); if (!r.width) continue;
                    let a = e.parentElement;
                    while (a && !['auto','scroll','hidden','clip'].includes(getComputedStyle(a).overflowX)) a = a.parentElement;
                    const lim = a ? a.getBoundingClientRect().right : innerWidth;
                    if (!a && r.right > innerWidth + 1) out.push(`${e.tagName}.${e.className} right=${Math.round(r.right)} > viewport`);
                  }
                  if (document.documentElement.scrollWidth > innerWidth) out.unshift('PAGE scrolls sideways: ' + document.documentElement.scrollWidth);
                  return [...new Set(out)].slice(0, 12);
                }""")
                print(theme, name, bad or "ok")
                await pg.screenshot(path=str(OUT / f"long-{theme}-{name}.png"), full_page=True)
                if name == "desktop" and theme == "dark":
                    await pg.locator("tr.row").nth(1).click()
                    await pg.wait_for_timeout(600)
                    await pg.screenshot(path=str(OUT / "long-dark-error.png"), full_page=True)
                await pg.close()
        await b.close()

asyncio.run(main())
