import asyncio
from playwright.async_api import async_playwright

URL = "https://www.whitehouse.gov/arcade/rio-run/"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(
            viewport={"width": 1440, "height": 956}
        )

        print("Opening Rio Run...")
        await page.goto(URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        game = page.locator("canvas.pixel-screen")
        await game.click(position={"x": 720, "y": 478})
        await page.wait_for_timeout(1000)

        directions = [
            ("w", "UP"),
            ("a", "LEFT"),
            ("d", "RIGHT"),
            ("s", "DOWN")
        ]

        for key, name in directions:
            print("Testing", name)

            await page.keyboard.down(key)
            await page.wait_for_timeout(1200)
            await page.keyboard.up(key)

            await page.wait_for_timeout(500)
            await page.screenshot(path=f"after_{name.lower()}.png")

        print("All screenshots saved!")

        await browser.close()

asyncio.run(main())
