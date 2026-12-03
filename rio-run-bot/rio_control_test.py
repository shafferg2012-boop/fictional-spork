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
            viewport={"width": 1440, "height": 1100}
        )

        await page.goto(URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(4000)

        canvas = page.locator("canvas").first
        await canvas.wait_for()

        bounds = await canvas.bounding_box()
        x = bounds["x"] + bounds["width"] / 2
        y = bounds["y"] + bounds["height"] / 2

        await page.mouse.click(x, y)
        await page.keyboard.press("Space")
        await page.wait_for_timeout(1000)

        await page.screenshot(path="rio_before_move.png")

        print("Holding RIGHT arrow for 1 second...")
        await page.keyboard.down("ArrowRight")
        await page.wait_for_timeout(1000)
        await page.keyboard.up("ArrowRight")

        await page.wait_for_timeout(500)
        await page.screenshot(path="rio_after_move.png")

        print("Saved rio_before_move.png")
        print("Saved rio_after_move.png")

        await browser.close()

asyncio.run(main())
