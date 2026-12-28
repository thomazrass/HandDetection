"""Draw the anchored app wheel and return the highlighted sector."""
import math
import cv2
import numpy as np

import config
from ui.app_icons import draw_icon


def sector_at(pinch, center, inner, outer):
    """Return the hovered sector clockwise from the top, or None off the ring."""
    dx, dy = pinch[0] - center[0], pinch[1] - center[1]

    if not inner <= math.hypot(dx, dy) <= outer:
        return None

    # The first wedge starts at -118 degrees, with a 4-degree gap after each.
    angle = (math.degrees(math.atan2(dy, dx)) + 118) % 360
    return int(angle // 60) if angle % 60 <= 56 else None


def geometry(frame, anchor):
    height, width = frame.shape[:2]
    radius = max(1, round(min(width, height) * 0.17))
    x, y = anchor
    center = (max(radius, min(width - radius, x)),
              max(radius, min(height - radius, y)))

    return center, radius

def draw_wheel(frame, anchor, pinch):
    center, radius = geometry(frame, anchor)
    # Keep the center transparent.
    cx, cy = center
    roi = frame[cy-radius:cy+radius, cx-radius:cx+radius]
    layer = roi.copy()
    origin = (radius, radius)
    inner = max(1, round(radius * 0.52))
    outer = max(1, round(radius * 0.96))

    # Clamping near a frame edge can put the opening pinch over a wedge.
    hovered = None
    if math.dist(pinch, anchor) >= radius * 0.1:
        hovered = sector_at(pinch, center, inner, outer)

    for i in range(6):
        start = i * 60 - 118
        rim = cv2.ellipse2Poly(origin, (outer, outer), 0, start, start + 56, 3)
        hub = cv2.ellipse2Poly(origin, (inner, inner), 0, start, start + 56, 3)
        sector = np.vstack((rim, hub[::-1]))
        active = i == hovered
        fill = (255, 132, 10) if active else (24, 21, 20)
        cv2.fillPoly(layer, [sector], fill, cv2.LINE_AA)
        cv2.polylines(layer, [sector], True, (220, 220, 220), 2 if active else 1, cv2.LINE_AA)
    cv2.addWeighted(layer, 0.68, roi, 0.32, 0, dst=roi)
    # Composite after the translucent backing so the icons stay opaque.
    if radius >= 10:
        distance = (inner + outer) / 2
        for i, app in enumerate(config.WHEEL_APPS):
            angle = math.radians(i * 60 - 90)
            x = round(cx + distance * math.cos(angle))
            y = round(cy + distance * math.sin(angle))
            draw_icon(frame, app, x, y, round(radius * 0.38))
    return hovered
