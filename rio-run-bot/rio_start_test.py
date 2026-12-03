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

        await page.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_timeout(8000)

        canvases = page.locator("canvas")
        print("Canvases:", await canvases.count())

        for i in range(await canvases.count()):
            box = await canvases.nth(i).bounding_box()
            print("Canvas", i, box)

        if await canvases.count():
            canvas = canvases.last
            box = await canvas.bounding_box()

            if box:
                x = box["x"] + box["width"] / 2
                y = box["y"] + box["height"] / 2

                print("Clicking game center...")
                await page.mouse.click(x, y)
                await page.wait_for_timeout(500)

                print("Sending SPACE...")
                for _ in range(3):
                    await page.keyboard.down("Space")
                    await page.wait_for_timeout(200)
                    await page.keyboard.up("Space")
                    await page.wait_for_timeout(700)

        await page.screenshot(path="rio_start_test.png", full_page=True)
        print("Saved rio_start_test.png")

        await browser.close()

asyncio.run(main())
