import asyncio
import threading
import http.server
import socketserver
import cv2
import numpy as np
import time
import os
from playwright.async_api import async_playwright

GAME_URL = "https://www.whitehouse.gov/arcade/rio-run/"
VIEWER_PORT = 8765

# Enemy colors to detect
RED_LOW = np.array([0, 90, 60])
RED_HIGH = np.array([15, 255, 255])
RED_LOW_2 = np.array([165, 90, 60])
RED_HIGH_2 = np.array([180, 255, 255])

GREEN_LOW = np.array([35, 65, 45])
GREEN_HIGH = np.array([90, 255, 255])

latest_image = None
running = True


class ViewerHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global latest_image

        if self.path == "/latest.jpg":
            if latest_image is None:
                self.send_response(503)
                self.end_headers()
                return

            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(latest_image)))
            self.end_headers()
            self.wfile.write(latest_image)
        else:
            page = b"""
            <html>
            <head>
            <title>RIO RUN ENEMY TRACKER</title>
            <style>
            body {
                background:#101010;
                color:white;
                font-family:Arial;
                text-align:center;
            }
            img {
                width:95%;
                max-width:1200px;
                border:2px solid #555;
            }
            </style>
            </head>
            <body>
            <h2>RIO RUN - ENEMY TRACKER</h2>
            <p>Green box = detected enemy | Yellow line = screen center</p>
            <img id="screen">
            <script>
            async function update() {
                try {
                    const response = await fetch('/latest.jpg?t=' + Date.now());
                    if (response.ok) {
                        const blob = await response.blob();
                        const old = document.getElementById('screen').src;
                        const url = URL.createObjectURL(blob);
                        document.getElementById('screen').src = url;
                        if (old.startsWith('blob:')) URL.revokeObjectURL(old);
                    }
                } catch(e) {}
                setTimeout(update, 200);
            }
            update();
            </script>
            </body>
            </html>
            """
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(page)

    def log_message(self, *args):
        pass


def start_viewer():
    server = socketserver.ThreadingTCPServer(
        ("0.0.0.0", VIEWER_PORT), ViewerHandler
    )
    server.daemon_threads = True
    server.serve_forever()


def find_enemies(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    red1 = cv2.inRange(hsv, RED_LOW, RED_HIGH)
    red2 = cv2.inRange(hsv, RED_LOW_2, RED_HIGH_2)
    green = cv2.inRange(hsv, GREEN_LOW, GREEN_HIGH)

    mask = cv2.bitwise_or(red1, red2)
    mask = cv2.bitwise_or(mask, green)

    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(
        mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    enemies = []

    height, width = frame.shape[:2]

    for contour in contours:
        area = cv2.contourArea(contour)
        x, y, w, h = cv2.boundingRect(contour)

        if area < 35:
            continue
        if w < 7 or h < 7:
            continue
        if w > width * 0.30 or h > height * 0.30:
            continue

        center_x = x + w // 2
        center_y = y + h // 2

        enemies.append({
            "x": center_x,
            "y": center_y,
            "w": w,
            "h": h,
            "area": area
        })

    return enemies


def choose_enemy(enemies, width, height):
    if not enemies:
        return None

    # Prefer the largest visible enemy, avoiding tiny colored details.
    # A slight preference is given to enemies closer to the bottom,
    # since they are generally closer to the player in a forward runner.
    def score(enemy):
        size_score = enemy["area"]
        distance_score = enemy["y"] / height
        return size_score * (1.0 + distance_score * 0.35)

    return max(enemies, key=score)


async def main():
    global latest_image, running

    threading.Thread(target=start_viewer, daemon=True).start()

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-dev-shm-usage"]
        )

        page = await browser.new_page(
            viewport={"width": 1440, "height": 1066}
        )

        print("Opening Rio Run...")
        await page.goto(GAME_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)

        canvases = page.locator("canvas")
        count = await canvases.count()

        if count == 0:
            print("ERROR: No game canvas found.")
            await browser.close()
            return

        canvas = canvases.first
        await canvas.click()
        await page.wait_for_timeout(1000)

        print("Game canvas focused.")
        print("Starting game...")
        await page.keyboard.press("Space")
        await page.wait_for_timeout(1500)

        print("BOT 9.0 RUNNING")
        print("Enemy-only tracking: player detection is disabled.")
        print(f"Live viewer: forwarded port {VIEWER_PORT}")
        print("Press CTRL+C to stop.")

        current_key = None
        last_print = 0

        try:
            while True:
                screenshot = await canvas.screenshot()
                frame_array = np.frombuffer(screenshot, dtype=np.uint8)
                frame = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)

                if frame is None:
                    await asyncio.sleep(0.05)
                    continue

                height, width = frame.shape[:2]
                center_x = width // 2
                center_y = height // 2

                enemies = find_enemies(frame)
                target = choose_enemy(enemies, width, height)

                # Draw center guides
                cv2.line(
                    frame, (center_x, 0), (center_x, height),
                    (0, 255, 255), 2
                )

                cv2.line(
                    frame, (0, center_y), (width, center_y),
                    (0, 255, 255), 1
                )

                desired_key = None

                if target:
                    tx = target["x"]
                    ty = target["y"]

                    cv2.rectangle(
                        frame,
                        (tx - target["w"] // 2, ty - target["h"] // 2),
                        (tx + target["w"] // 2, ty + target["h"] // 2),
                        (0, 255, 0), 3
                    )

                    cv2.circle(frame, (tx, ty), 7, (0, 255, 0), -1)

                    dx = tx - center_x
                    dy = ty - center_y

                    # Auto-forward movement is left alone.
                    # Steer horizontally toward the detected enemy.
                    dead_zone = width * 0.07

                    if dx < -dead_zone:
                        desired_key = "ArrowLeft"
                    elif dx > dead_zone:
                        desired_key = "ArrowRight"

                    # Only steer up/down if the enemy is far outside
                    # the vertical alignment zone.
                    elif dy < -height * 0.28:
                        desired_key = "ArrowUp"
                    elif dy > height * 0.28:
                        desired_key = "ArrowDown"

                    cv2.putText(
                        frame,
                        f"ENEMY DETECTED  dx={dx} dy={dy}",
                        (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (0, 255, 0), 2
                    )

                    cv2.putText(
                        frame,
                        f"STEERING: {desired_key or 'CENTERED'}",
                        (20, 70),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (255, 255, 255), 2
                    )

                else:
                    cv2.putText(
                        frame,
                        "SEARCHING FOR ENEMY...",
                        (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8, (0, 0, 255), 2
                    )

                # Release the previous key when changing direction.
                if current_key != desired_key:
                    if current_key:
                        await page.keyboard.up(current_key)

                    if desired_key:
                        await page.keyboard.down(desired_key)

                    current_key = desired_key

                # Publish annotated game image.
                ok, encoded = cv2.imencode(
                    ".jpg", frame,
                    [int(cv2.IMWRITE_JPEG_QUALITY), 80]
                )

                if ok:
                    latest_image = encoded.tobytes()

                if time.time() - last_print > 1:
                    if target:
                        print(
                            f"Enemy at ({target['x']}, {target['y']})"
                            f" | Direction: {desired_key or 'CENTER'}"
                        )
                    else:
                        print("No enemy detected - searching...")
                    last_print = time.time()

                await asyncio.sleep(0.04)

        except KeyboardInterrupt:
            print("\nStopping bot...")

        finally:
            running = False
            if current_key:
                try:
                    await page.keyboard.up(current_key)
                except Exception:
                    pass

            await browser.close()
            print("Bot stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Stopped.")
