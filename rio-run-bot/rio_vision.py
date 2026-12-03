import cv2
import numpy as np
import json
import os
import sys

IMAGE = "rio_game_playing.png"
TEMPLATE = "blue_suit_template.png"
OUTPUT = "rio_vision_result.png"

if not os.path.exists(IMAGE):
    print("ERROR: Screenshot not found")
    sys.exit(1)

img = cv2.imread(IMAGE)

if img is None:
    print("ERROR: Could not open screenshot")
    sys.exit(1)

h, w = img.shape[:2]

# Create the character template once from the known
# old-man position in the supplied 1440x1694 screenshot.
if not os.path.exists(TEMPLATE):
    if w != 1440 or h != 1694:
        print("ERROR: Screenshot dimensions differ from reference.")
        print("Expected 1440x1694; received", w, "x", h)
        sys.exit(1)

    template = img[620:668, 470:510].copy()
    cv2.imwrite(TEMPLATE, template)
    print("Created blue-suit character template.")

template = cv2.imread(TEMPLATE)

if template is None:
    print("ERROR: Could not load character template")
    sys.exit(1)

# Search only inside the game arena.
left = int(w * 0.205)
right = int(w * 0.795)
top = int(h * 0.135)
bottom = int(h * 0.635)

arena = img[top:bottom, left:right]

# Search at several sizes in case the game display changes slightly.
best = None

for scale in [0.85, 0.90, 0.95, 1.0, 1.05, 1.10, 1.15]:
    tw = int(template.shape[1] * scale)
    th = int(template.shape[0] * scale)

    if tw >= arena.shape[1] or th >= arena.shape[0]:
        continue

    resized = cv2.resize(
        template, (tw, th),
        interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    )

    result = cv2.matchTemplate(
        arena, resized, cv2.TM_CCOEFF_NORMED
    )

    _, score, _, location = cv2.minMaxLoc(result)

    if best is None or score > best["score"]:
        best = {
            "score": float(score),
            "x": int(location[0] + left),
            "y": int(location[1] + top),
            "width": tw,
            "height": th,
            "scale": scale
        }

# Draw arena.
cv2.rectangle(
    img, (left, top), (right, bottom),
    (0, 255, 255), 3
)

detected = best is not None and best["score"] >= 0.65

if detected:
    x, y = best["x"], best["y"]
    bw, bh = best["width"], best["height"]

    cv2.rectangle(
        img, (x-5, y-5), (x+bw+5, y+bh+5),
        (0, 255, 0), 3
    )

    cv2.putText(
        img, "BLUE SUIT PLAYER",
        (x, max(25, y-12)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65, (0, 255, 0), 2
    )

report = {
    "version": "2.4",
    "method": "template matching",
    "template": TEMPLATE,
    "player_detected": detected,
    "best_match": best
}

with open("rio_vision_report.json", "w") as f:
    json.dump(report, f, indent=2)

cv2.imwrite(OUTPUT, img)

print("\nRIO RUN VISION 2.4")
print("=" * 40)

if best:
    print("Match confidence:", round(best["score"], 4))
    print("Position:", best["x"], best["y"])
    print("Scale:", best["scale"])

if detected:
    print("\nBLUE SUIT PLAYER FOUND!")
else:
    print("\nPLAYER NOT CONFIRMED.")
    print("Best match was below the confidence threshold.")

print("\nSaved:", OUTPUT)
print("Saved:", TEMPLATE)
print("Saved: rio_vision_report.json")
