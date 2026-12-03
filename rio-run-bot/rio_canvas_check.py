import asyncio
from playwright.async_api import async_playwright

URL = "https://www.whitehouse.gov/arcade/rio-run/"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        page = await browser.new_page(
            viewport={"width": 1440, "height": 956}
        )

        await page.goto(URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        canvases = await page.locator("canvas").evaluate_all("""
            els => els.map((c, i) => {
                const r = c.getBoundingClientRect();
                return {
                    index: i,
                    width: c.width,
                    height: c.height,
                    x: Math.round(r.x),
                    y: Math.round(r.y),
                    displayWidth: Math.round(r.width),
                    displayHeight: Math.round(r.height)
                };
            })
        """)

        print("\\nCANVAS DETECTION RESULTS")
        for item in canvases:
            print(item)

        await page.screenshot(path="rio_canvas_check.png")
        print("\\nSaved rio_canvas_check.png")

        await browser.close()

asyncio.run(main())
