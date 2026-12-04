import asyncio
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "static/index.html").read_text(encoding="utf-8")
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome"); pg = await b.new_page(viewport={"width": 390, "height": 844})
        await pg.route("http://desk.test/", lambda r: r.fulfill(body=html, content_type="text/html"))
        await pg.route("**/api/parse*", lambda r: r.fulfill(json={"error": "ValueError: " + "a" * 300, "problems": ["error"]}))
        await pg.goto("http://desk.test/")
        await pg.set_input_files("input[type=file]", [{"name": "TRANSPORTER_BILL_LONG_NAME.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1"}])
        await pg.wait_for_timeout(800)
        await pg.locator("tr.row").nth(0).click(); await pg.wait_for_timeout(600)
        print(await pg.evaluate("[...document.querySelectorAll('thead th')].map(t=>t.className+':'+Math.round(t.getBoundingClientRect().width)+':'+getComputedStyle(t).display)"))
        print(await pg.evaluate("[document.querySelector('#board').clientWidth, document.querySelector('#board table').getBoundingClientRect().width]"))
        await b.close()
asyncio.run(main())
