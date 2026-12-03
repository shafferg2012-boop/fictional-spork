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

        print("[1] Opening Rio Run...")
        await page.goto(URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)

        canvas = page.locator("canvas").first
        await canvas.scroll_into_view_if_needed()
        await canvas.click(position={"x": 500, "y": 400})
        await page.wait_for_timeout(500)

        print("[2] Starting game...")
        await page.keyboard.press("Space")
        await page.wait_for_timeout(1500)

        directions = [
            ("LEFT", "ArrowLeft"),
            ("RIGHT", "ArrowRight"),
            ("UP", "ArrowUp"),
            ("DOWN", "ArrowDown"),
        ]

        for name, key in directions:
            print(f"[3] Pressing {name}...")
            await page.keyboard.down(key)
            await page.wait_for_timeout(350)
            await page.keyboard.up(key)
            await page.wait_for_timeout(500)

            filename = f"rio_after_{name.lower()}.png"
            await page.screenshot(path=filename)
            print(f"Saved {filename}")

        print("[4] Test complete.")
        await browser.close()

asyncio.run(main())
