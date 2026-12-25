"""Visual-only radial wheel centered on the OK gesture."""
import cv2
import numpy as np


def draw_wheel(frame, points):
    height, width = frame.shape[:2]
    radius = max(1, round(min(width, height) * 0.17))
    x = round((points[4][1] + points[8][1]) / 2)
    y = round((points[4][2] + points[8][2]) / 2)
    center = (max(radius, min(width - radius, x)),
              max(radius, min(height - radius, y)))

    # Leave the pinch visible through the middle of the wheel.
    cx, cy = center
    roi = frame[cy-radius:cy+radius, cx-radius:cx+radius]
    layer = roi.copy()
    origin = (radius, radius)
    inner = max(1, round(radius * 0.52))
    outer = max(1, round(radius * 0.96))
    for i in range(6):
        start = i * 60 - 118
        rim = cv2.ellipse2Poly(origin, (outer, outer), 0, start, start + 56, 3)
        hub = cv2.ellipse2Poly(origin, (inner, inner), 0, start, start + 56, 3)
        sector = np.vstack((rim, hub[::-1]))
        cv2.fillPoly(layer, [sector], (24, 21, 20), cv2.LINE_AA)
        cv2.polylines(layer, [sector], True, (220, 220, 220), 1, cv2.LINE_AA)
    cv2.addWeighted(layer, 0.68, roi, 0.32, 0, dst=roi)
