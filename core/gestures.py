"""Hand selection, gesture classification and stable mode transitions."""
import math

import config


def confident_fingers(points, tips):
    """Reject ambiguous up/down poses using the same joints as fingersUp."""
    if len(points) != 21:
        return False
    palm = math.dist(points[0][1:], points[9][1:])
    return palm > 0 and all(
        abs(points[tip][2] - points[tip - 2][2]) >= config.FINGER_MARGIN * palm
        for tip in tips
    )


def ok_sign(points, active=False, *, released=False):
    """Check the wheel pinch or its release with the other three fingers extended."""
    if len(points) != 21:
        return False
    wrist = points[0][1:]
    palm = math.dist(wrist, points[9][1:])
    threshold = config.PINCH_RELEASE if active or released else config.PINCH_PRESS
    opened = math.dist(points[4][1:], points[8][1:]) > threshold * palm
    if palm < config.MOUSE_MIN_PALM or opened != released:
        return False

    for base in (9, 13, 17):
        reach = math.dist(wrist, points[base + 3][1:])
        if reach < math.dist(wrist, points[base][1:]) + 0.22 * palm:
            return False
        if reach < math.dist(wrist, points[base + 1][1:]):
            return False
    return True


def palm_center(hand):
    landmarks = [hand.landmark[i] for i in (0, 5, 9, 13, 17)]
    return sum(p.x for p in landmarks) / 5, sum(p.y for p in landmarks) / 5


def palms_close(hands, width, height):
    # Include vertical separation so stacked hands don't arm fullscreen.
    x1, y1 = palm_center(hands[0])
    x2, y2 = palm_center(hands[1])
    return math.hypot(x1 - x2, (y1 - y2) * height / width) <= config.FULLSCREEN_CLOSE


class ModeFilter:
    def __init__(self):
        self.active = "idle"
        self.candidate = None
        self.frames = 0

    def update(self, detected, hand_count):
        # Missing input reaches this point only after the grace period.
        if not hand_count:
            self.active = "idle"
        if detected == self.active or not hand_count:
            self.candidate = None
            self.frames = 0
            return self.active

        if detected != self.candidate:
            self.candidate = detected
            self.frames = 0
        self.frames += 1

        if self.frames < config.SWITCH_FRAMES:
            return None

        self.active = detected
        self.candidate = None
        self.frames = 0
        return self.active


def select_controls(results, width, height, spread, now):
    """Return the number of controlling hands and the single-hand landmark index."""
    hands = results.multi_hand_landmarks or []
    if len(hands) < 2:
        return len(hands), 0

    # Keep both hands involved until an armed spread finishes or expires.
    armed = (spread.armed_at is not None
             and now - spread.armed_at <= config.FULLSCREEN_TIMEOUT
             and spread.last_seen is not None
             and now - spread.last_seen < config.TRACKING_GRACE)
    if armed or palms_close(hands, width, height):
        return 2, None

    # MediaPipe's handedness labels match the mirrored input, even with crossed arms.
    labels = results.multi_handedness or []
    if len(labels) == 2 and all(hand.classification for hand in labels):
        right = [i for i, hand in enumerate(labels) if hand.classification[0].label == "Right"]
        if len(right) == 1:
            return 1, right[0]

    # Ambiguous labels: use the palm on the right of the mirrored preview.
    return 1, max(range(2), key=lambda i: palm_center(hands[i])[0])


def choose_mode(count, fingers, scroll_y=None, angle=None):
    if count == 2:
        return "fullscreen"
    if not fingers:
        return "idle"
    if angle is not None:
        return "volume"
    if scroll_y is not None:
        return "scroll"
    if not any(fingers[2:]):
        return "mouse"
    return "idle"
