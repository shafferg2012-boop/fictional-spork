import asyncio
import cv2
import numpy as np
import csv
import time
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://www.whitehouse.gov/arcade/rio-run/"
TEMPLATE_FILE = "blue_suit_template.png"
CSV_FILE = "rio_live_tracking.csv"
LATEST_IMAGE = "rio_live_latest.png"

# Movement timing. Increase STEP_TIME if the character moves too slowly.
STEP_TIME = 0.13
PAUSE_TIME = 0.06
EDGE_MARGIN = 42

template = cv2.imread(TEMPLATE_FILE)
if template is None:
    raise SystemExit("Missing blue_suit_template.png")

def find_player(img):
    best = None

    for scale in [0.75, 0.85, 0.95, 1.0, 1.10, 1.20, 1.30]:
        w = int(template.shape[1] * scale)
        h = int(template.shape[0] * scale)

        if w >= img.shape[1] or h >= img.shape[0]:
            continue

        sample = cv2.resize(template, (w, h))
        result = cv2.matchTemplate(
            img, sample, cv2.TM_CCOEFF_NORMED
        )
        _, score, _, location = cv2.minMaxLoc(result)

        if best is None or score > best["score"]:
            best = {
                "x": location[0],
                "y": location[1],
                "w": w,
                "h": h,
                "score": float(score)
            }

    if best and best["score"] >= 0.48:
        best["cx"] = best["x"] + best["w"] // 2
        best["cy"] = best["y"] + best["h"] // 2
        return best

    return None


def find_targets(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    # Red and green clothing colors. The blue player is tracked separately.
    red1 = cv2.inRange(hsv, np.array([0, 90, 55]),
                       np.array([13, 255, 255]))
    red2 = cv2.inRange(hsv, np.array([168, 90, 55]),
                       np.array([180, 255, 255]))
    green = cv2.inRange(hsv, np.array([35, 75, 45]),
                        np.array([90, 255, 255]))

    mask = cv2.bitwise_or(red1, red2)
    mask = cv2.bitwise_or(mask, green)

    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    contours, _ = cv2.findContours(
        mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    targets = []

    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = cv2.contourArea(contour)

        # Filter out tiny specks and large background areas.
        if 45 <= area <= 1800 and 7 <= w <= 75 and 6 <= h <= 65:
            targets.append({
                "x": x, "y": y, "w": w, "h": h,
                "cx": x + w // 2,
                "cy": y + h // 2
            })

    return targets


async def move_key(page, key):
    await page.keyboard.down(key)
    await page.wait_for_timeout(int(STEP_TIME * 1000))
    await page.keyboard.up(key)
    await page.wait_for_timeout(int(PAUSE_TIME * 1000))


async def main():
    print("\n======================================")
    print("       RIO RUN BOT 5.0")
    print("   PLAYER TRACKING + AUTO MOVEMENT")
    print("======================================")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )

        page = await browser.new_page(
            viewport={"width": 1440, "height": 1100}
        )

        try:
            print("[1] Opening Rio Run...")
            await page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=90000
            )
            await page.wait_for_timeout(8000)

            canvases = page.locator("canvas")
            count = await canvases.count()

            if count == 0:
                raise SystemExit("No game canvas found.")

            # Use the largest canvas on the page.
            chosen = None
            largest = 0

            for i in range(count):
                box = await canvases.nth(i).bounding_box()
                if box:
                    area = box["width"] * box["height"]
                    if area > largest:
                        largest = area
                        chosen = canvases.nth(i)

            if chosen is None:
                raise SystemExit("Could not locate the game canvas.")

            print("[2] Clicking game canvas to focus controls...")
            await chosen.scroll_into_view_if_needed()
            await chosen.click()
            await page.wait_for_timeout(500)

            print("[3] Starting game...")
            await page.keyboard.press("Space")
            await page.wait_for_timeout(1200)

            print("[4] Tracking and steering. Press Ctrl+C to stop.")
            start = time.time()
            frame = 0
            previous = None

            with open(CSV_FILE, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "frame", "seconds", "player_x", "player_y",
                    "target_x", "target_y", "confidence", "move"
                ])

                while True:
                    raw = await chosen.screenshot()
                    img = cv2.imdecode(
                        np.frombuffer(raw, np.uint8),
                        cv2.IMREAD_COLOR
                    )

                    if img is None:
                        await page.wait_for_timeout(100)
                        continue

                    frame += 1
                    height, width = img.shape[:2]

                    player = find_player(img)
                    targets = find_targets(img)
                    move = "WAIT"
                    target = None

                    if player:
                        px, py = player["cx"], player["cy"]

                        cv2.rectangle(
                            img,
                            (player["x"], player["y"]),
                            (player["x"] + player["w"],
                             player["y"] + player["h"]),
                            (0, 255, 0), 2
                        )
                        cv2.putText(
                            img, "BLUE PLAYER",
                            (player["x"], max(18, player["y"] - 5)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                            (0, 255, 0), 2
                        )

                        # Select the nearest detected target.
                        if targets:
                            target = min(
                                targets,
                                key=lambda t:
                                (t["cx"] - px) ** 2 +
                                (t["cy"] - py) ** 2
                            )

                            cv2.circle(
                                img, (target["cx"], target["cy"]),
                                12, (255, 0, 255), 2
                            )

                        # Stay away from the arena edges.
                        if px < EDGE_MARGIN:
                            move = "ArrowRight"
                        elif px > width - EDGE_MARGIN:
                            move = "ArrowLeft"
                        elif py < EDGE_MARGIN:
                            move = "ArrowDown"
                        elif py > height - EDGE_MARGIN:
                            move = "ArrowUp"

                        elif target:
                            dx = target["cx"] - px
                            dy = target["cy"] - py

                            # Move along the larger distance first.
                            if abs(dx) > abs(dy):
                                move = "ArrowRight" if dx > 0 else "ArrowLeft"
                            else:
                                move = "ArrowDown" if dy > 0 else "ArrowUp"

                        if move != "WAIT":
                            await move_key(page, move)

                        writer.writerow([
                            frame, round(time.time() - start, 2),
                            px, py,
                            target["cx"] if target else "",
                            target["cy"] if target else "",
                            round(player["score"], 3), move
                        ])

                        if frame % 5 == 0:
                            print(
                                f"Frame {frame:04d} | "
                                f"PLAYER ({px},{py}) | "
                                f"Targets: {len(targets)} | "
                                f"Move: {move} | "
                                f"Confidence: {player['score']:.2f}"
                            )

                    else:
                        print(
                            f"Frame {frame:04d} | PLAYER NOT FOUND "
                            f"| Targets: {len(targets)}"
                        )
                        await page.wait_for_timeout(150)

                    cv2.imwrite(LATEST_IMAGE, img)
                    f.flush()

                    # Avoid a tight screenshot loop.
                    await page.wait_for_timeout(70)

        finally:
            await browser.close()


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("\nBOT STOPPED.")
    print("Tracking saved:", CSV_FILE)
