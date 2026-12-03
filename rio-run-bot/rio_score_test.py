import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 1066})

        await page.goto(
            "https://www.whitehouse.gov/arcade/rio-run/",
            wait_until="domcontentloaded"
        )
        await page.wait_for_timeout(5000)

        print("\n===== GAME TEXT =====")
        print((await page.locator("body").inner_text())[:5000])

        print("\n===== GAME CANVAS =====")
        canvas = page.locator("canvas").first
        await canvas.screenshot(path="rio_score_screen.png")
        print("Saved rio_score_screen.png")

        print("\n===== PAGE ELEMENTS =====")
        for item in await page.locator("body *").evaluate_all(
            """els => els.filter(e =>
                e.children.length === 0 &&
                e.innerText &&
                /score|points|coin/i.test(e.innerText)
            ).map(e => ({
                tag: e.tagName,
                text: e.innerText,
                id: e.id,
                className: String(e.className)
            }))"""
        ):
            print(item)

        await browser.close()

asyncio.run(main())
