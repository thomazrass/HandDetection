"""Guided hand calibration. Store normalized measurements only."""

import json
import math
from pathlib import Path
from statistics import median

import config

PROFILE = Path(__file__).resolve().parent.parent / ".hand-calibration.json"

PROMPTS = (
    "Pinch thumb and index together",
    "Spread thumb and index comfortably",
    "Open pinch at your upper left limit",
    "Open pinch at your lower right limit",
)


# Validate the entire profile before changing any controller settings.
def apply(values):
    if not isinstance(values, list) or len(values) != 6:
        return False
    if not all(type(x) in (int, float) and 0 <= x <= 4 for x in values):
        return False

    # Gaps are measured in palm lengths. Bounds are fractions of the camera frame.
    closed, opened, left, top, right, bottom = values
    span = opened - closed

    if closed > 0.5 or span < 0.45 or right > 1 or bottom > 1:
        return False

    # A tiny movement range would amplify small hand movements.
    if right - left < 0.22 or bottom - top < 0.22:
        return False

    # Separate press and release thresholds prevent repeated clicks near the boundary.
    config.PINCH_PRESS = closed + 0.15 * span
    config.PINCH_RELEASE = closed + 0.32 * span
    config.PINCH_AIM = closed + 0.48 * span

    # Leave room at both ends so a relaxed gesture can reach 0% and 100%.
    config.VOLUME_CLOSED = closed + 0.10 * span
    config.VOLUME_OPEN = opened - 0.10 * span

    config.MOUSE_BOUNDS = (left, top, right, bottom)

    return True


def load():
    try:
        return apply(json.loads(PROFILE.read_text()))
    except (OSError, ValueError):
        return False


class Guide:
    def __init__(self):
        self.values = []
        self.stage = 0
        self.samples = []

    def update(self, points, width, height, now):
        """Return the prompt and whether calibration has completed."""
        prompt = f"{self.stage + 1}/4  {PROMPTS[self.stage]}"

        # Only count consecutive frames with a clearly visible hand.
        if not points:
            self.samples.clear()
            return "Show one hand", False

        # Use the wrist (0) to middle knuckle (9) distance as the palm length.
        palm = math.dist(points[0][1:], points[9][1:])
        if palm < max(config.MOUSE_MIN_PALM, config.VOLUME_MIN_PALM):
            self.samples.clear()
            return "Move closer and face palm forward", False

        # Divide by palm length to account for changes in distance from the camera.
        thumb, index = points[4][1:], points[8][1:]
        gap = math.dist(thumb, index) / palm

        # Track the midpoint between the fingertips, as the mouse controller does.
        x = (thumb[0] + index[0]) / (2 * width)
        y = (thumb[1] + index[1]) / (2 * height)

        # The first two poses establish the closed and open pinch distances.
        if self.stage == 0:
            valid = gap <= 0.5
        elif self.stage == 1:
            valid = self.values[0] + 0.45 <= gap <= 4
        else:

            # For both corners, keep the pinch at least halfway open.
            valid = gap >= sum(self.values[:2]) / 2

            # Image coordinates increase to the right and downward.
            if self.stage == 2:
                valid = valid and 0 <= x < 0.45 and 0 <= y < 0.45
            else:
                valid = valid and 0.55 < x <= 1 and 0.55 < y <= 1
                valid = valid and x - self.values[2] >= 0.22 and y - self.values[3] >= 0.22

        if not valid:
            self.samples.clear()
            return prompt, False


        # Use a separate tolerance for pinch distance and pointer position.
        sample = (gap,) if self.stage < 2 else (x, y)
        tolerance = 0.12 if self.stage < 2 else 0.05

        # Restart the hold after a tracking gap or drift from the first sample.
        if self.samples and (now - self.samples[-1][0] > 0.25 or math.dist(sample, self.samples[0][1]) > tolerance):
            self.samples.clear()

        self.samples.append((now, sample))
        progress = (now - self.samples[0][0]) / max(0.01, config.CALIBRATION_HOLD)

        # Require at least five readings even if the frame rate drops.
        if progress < 1 or len(self.samples) < 5:
            return f"{prompt}  {min(99, int(progress * 100))}%", False


        # Take the median of each coordinate separately to reduce the effect of jitter.
        self.values.extend(map(median, zip(*(v for _, v in self.samples))))
        self.samples.clear()
        self.stage += 1

        if self.stage < len(PROMPTS):
            return PROMPTS[self.stage], False

        if not apply(self.values):
            self.__init__()
            return "Try again with a wider range", False

        # Write a temporary file first so a failed write preserves the previous profile.
        try:
            temp = PROFILE.with_suffix(".tmp")
            temp.write_text(json.dumps(self.values))
            temp.replace(PROFILE)
        except OSError:
            return "Calibrated for this session only", True

        return "Calibration saved", True
