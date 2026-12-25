"""Palm-following volume indicator for the OpenCV preview."""
import math

import cv2
import numpy as np

AA = cv2.LINE_AA
WHITE = (255, 255, 255)


class VolumeDial:
    def __init__(self):
        self.center = None

    def draw(self, frame, points, angle, target, system):
        h, w = frame.shape[:2]
        if points:
            # Halfway between the wrist and the average fingertip position.
            
            # Get wrist coordinates
            wrist_x, wrist_y = points[0][1:]

            # Calculate average fingertip coordinates
            fingertip_x = 0
            fingertip_y = 0

            for i in (8, 12, 16, 20):
                fingertip_x += points[i][1]
                fingertip_y += points[i][2]

            fingertip_x /= 4
            fingertip_y /= 4

            # Calculate dial center
            center_x = (wrist_x + fingertip_x) / 2
            center_y = (wrist_y + fingertip_y) / 2

            center = (center_x, center_y)
        else:
            center = (w / 2, h / 2)
        if self.center is None:
            self.center = center
        self.center = tuple(old + .35 * (new - old) for old, new in zip(self.center, center))

        radius = max(1, min(w // 2, round(h * .135)))
        cx = max(radius, min(w - radius, round(self.center[0])))
        cy = min(h - radius, max(50 + radius, round(self.center[1])))
        center = (cx, cy)

        # A translucent backing keeps the percentage readable over the live feed.
        roi = frame[cy-radius:cy+radius, cx-radius:cx+radius]
        mask = np.zeros(roi.shape[:2], np.uint8)
        cv2.circle(mask, (radius, radius), radius - 1, 155, -1, AA)
        roi[:] = roi * (1 - mask[:, :, None].astype(np.float32) / 255)

        level = target if target is not None else system
        ring = round(radius * .88)
        if level:
            cv2.ellipse(frame, center, (ring, ring), 0, -90, -90 + level * 3.6,
                        WHITE, max(1, round(radius / 32)), AA)

        # A single dot follows the wrist independently of the volume arc.
        theta = math.radians(angle)
        marker = (round(cx + .72 * radius * math.sin(theta)),
                  round(cy - .72 * radius * math.cos(theta)))
        cv2.circle(frame, marker, max(1, round(radius / 22)), WHITE, -1, AA)

        text = "--" if level is None else f"{level}%"
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = radius / 82
        (width, height), _ = cv2.getTextSize(text, font, scale, 1)
        cv2.putText(frame, text, (cx - width // 2, cy + height // 2),
                    font, scale, WHITE, 1, AA)
