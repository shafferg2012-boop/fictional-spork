import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://www.whitehouse.gov/arcade/rio-run/"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )

        page = await browser.new_page(
            viewport={"width": 1440, "height": 1000}
        )

        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        print("\n[1/7] Opening Rio Run...")
        await page.goto(
            URL,
            wait_until="domcontentloaded",
            timeout=90000
        )
        await page.wait_for_timeout(10000)

        print("[2/7] Scanning page and game...")

        report = await page.evaluate("""() => {
            const rect = e => {
                const r = e.getBoundingClientRect();
                return {
                    x: Math.round(r.x),
                    y: Math.round(r.y),
                    width: Math.round(r.width),
                    height: Math.round(r.height),
                    right: Math.round(r.right),
                    bottom: Math.round(r.bottom)
                };
            };

            return {
                title: document.title,
                url: location.href,
                viewport: {
                    width: innerWidth,
                    height: innerHeight
                },
                pageText: document.body.innerText,
                canvases: [...document.querySelectorAll("canvas")].map(
                    e => ({
                        width: e.width,
                        height: e.height,
                        position: rect(e)
                    })
                ),
                buttons: [...document.querySelectorAll(
                    "button, [role=button]"
                )].map(e => ({
                    text: e.innerText,
                    aria: e.getAttribute("aria-label"),
                    position: rect(e)
                })),
                images: [...document.images].map(e => ({
                    src: e.currentSrc,
                    position: rect(e)
                })),
                elements: [...document.querySelectorAll("body *")]
                    .filter(e => {
                        const r = e.getBoundingClientRect();
                        return r.width > 100 && r.height > 100;
                    })
                    .slice(0, 150)
                    .map(e => ({
                        tag: e.tagName,
                        id: e.id,
                        className: String(e.className).slice(0, 150),
                        position: rect(e)
                    })),
                scripts: [...document.scripts].map(
                    e => e.src || "inline script"
                ),
                frames: [...document.querySelectorAll("iframe")].map(
                    e => e.src
                ),
                resources: performance.getEntriesByType("resource")
                    .map(e => e.name).slice(-250),
                keyboardEvents: "Arrow keys, WASD, M, R"
            };
        }""")

        report["javascriptErrors"] = errors

        print("[3/7] Saving initial screenshot...")
        await page.screenshot(
            path="rio_game_screenshot.png",
            full_page=True
        )

        print("[4/7] Testing keyboard controls...")
        for key in ["ArrowUp", "ArrowLeft", "ArrowRight", "ArrowDown"]:
            await page.keyboard.press(key)
            await page.wait_for_timeout(300)

        print("[5/7] Saving gameplay screenshot...")
        await page.screenshot(
            path="rio_game_playing.png",
            full_page=True
        )

        print("[6/7] Saving reports...")

        Path("rio_scan_report.json").write_text(
            json.dumps(report, indent=2),
            encoding="utf-8"
        )

        Path("rio_scan_report.txt").write_text(
            json.dumps(report, indent=2),
            encoding="utf-8"
        )

        print("[7/7] SCAN FINISHED")

        print("\n=== RESULTS ===")
        print("Title:", report["title"])
        print("Canvases:", len(report["canvases"]))
        print("Buttons:", len(report["buttons"]))
        print("Images:", len(report["images"]))
        print("Scripts:", len(report["scripts"]))
        print("Frames:", len(report["frames"]))
        print("Errors:", len(errors))

        print("\n=== CANVAS DETAILS ===")
        print(json.dumps(report["canvases"], indent=2))

        print("\n=== BUTTON DETAILS ===")
        print(json.dumps(report["buttons"], indent=2))

        print("\n=== GAME TEXT ===")
        print(report["pageText"][:5000])

        await browser.close()

asyncio.run(main())
