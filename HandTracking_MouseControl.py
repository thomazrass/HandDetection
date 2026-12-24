import time
import math
import autopy

import config
from one_euro import OneEuro


def movement_gain(previous, x, y, now, width=640, height=480):

    if previous is None:
        return 1.0

    px, py, timestamp = previous
    dt = now - timestamp

    if dt <= 0 or dt > config.MOUSE_SAMPLE_TIMEOUT:
        return 1.0

    # Normalize movement to the original camera resolution before measuring speed.
    speed = math.hypot((x - px) * 640 / width, (y - py) * 480 / height) / dt
    blend = max(0, min(1, (speed - config.SLOW_SPEED) / (config.FAST_SPEED - config.SLOW_SPEED)))
    # Smoothstep eases into and out of the acceleration range.
    blend = blend * blend * (3 - 2 * blend)
    return config.SLOW_GAIN + blend * (config.FAST_GAIN - config.SLOW_GAIN)


class Mouse:
    def __init__(self):
        self.wScr, self.hScr = autopy.screen.size()
        self.plocX, self.plocY = autopy.mouse.location()
        self.dragging = False
        self.filter = OneEuro()
        self.reset()

    def reset(self):
        if self.dragging:
            autopy.mouse.toggle(autopy.mouse.Button.LEFT, False)
        self.dragging = False
        self.filter.reset()
        self.previousSample = None
        self.dragOrigin = None
        self.detectionMode = False
        self.activationFrames = 0

        self.pressFrames = 0
        self.rightFrames = 0
        self.rightHeld = False
        self.rightReady = False
        self.target = None
        self.reanchor = False

    def pause(self):
        # Keep the button state but ignore motion across a tracking gap.
        self.previousSample = None
        self.pressFrames = 0
        self.filter.reset()
        self.rightFrames = 0
        self.reanchor = self.detectionMode
        self.activationFrames = 0

    def right_pose(self, points, fingers):
        # Keep the index extended and clear of the thumb to distinguish left clicks.
        if not points or self.dragging or not fingers[1] or any(fingers[3:]):
            return False
        palm = math.dist(points[0][1:], points[9][1:])
        thumb = points[4][1:]
        return (palm >= config.MOUSE_MIN_PALM
                and math.dist(thumb, points[8][1:]) >= config.PINCH_RELEASE * palm
                and math.dist(thumb, points[12][1:]) < config.RIGHT_RELEASE * palm)

    def update(self, lmList, fingers, wCam, hCam):
        thumb, index = lmList[4][1:], lmList[8][1:]
        x1, y1 = ((a + b) / 2 for a, b in zip(thumb, index))
        palm = math.dist(lmList[0][1:], lmList[9][1:])
        gap = math.dist(thumb, index) / max(1, palm)

        moving = False

        # Arm with an open pinch. The index can bend during a click.
        if palm < config.MOUSE_MIN_PALM:
            self.reset()
            return "IDLE"
        middle_gap = math.dist(thumb, lmList[12][1:]) / palm
        if middle_gap >= config.RIGHT_RELEASE:
            self.rightHeld = False
            self.rightReady = True

        # Freeze the pointer during approach and emit one click per pinch.
        if self.detectionMode and self.right_pose(lmList, fingers) and (self.rightReady or self.rightHeld):
            self.previousSample = None
            self.filter.reset()
            self.target = (self.plocX, self.plocY)
            self.pressFrames = 0
            if self.rightReady and middle_gap <= config.RIGHT_PRESS:
                self.rightFrames += 1
                if self.rightFrames >= config.CONFIRM_FRAMES:
                    autopy.mouse.click(autopy.mouse.Button.RIGHT)
                    self.rightHeld = True
                    self.rightReady = False
            else:
                self.rightFrames = 0
            return "RIGHT CLICK" if self.rightHeld else "LOCKED"

        self.rightFrames = 0
        if not self.detectionMode:
            ready = fingers[1] and not any(fingers[2:]) and gap >= config.PINCH_AIM
            self.activationFrames = self.activationFrames + 1 if ready else 0
            self.detectionMode = self.activationFrames >= config.MOUSE_ACTIVATION_FRAMES

        if self.reanchor:
            self.target = (self.plocX, self.plocY)
            if self.dragOrigin is not None:
                self.dragOrigin = (x1, y1)
                self.pressTime = time.monotonic()
            self.reanchor = False

        if gap > config.PINCH_PRESS or any(fingers[2:]):
            self.pressFrames = 0

        if self.detectionMode:
            if self.dragging and gap >= config.PINCH_RELEASE:
                autopy.mouse.toggle(autopy.mouse.Button.LEFT, False)
                self.dragging = False
                self.dragOrigin = None
            elif self.dragging:
                if self.dragOrigin is not None and math.dist((x1, y1), self.dragOrigin) >= config.DRAG_DEADZONE:
                    self.previousSample = (*self.dragOrigin, self.pressTime)
                    self.dragOrigin = None
                moving = self.dragOrigin is None
            elif any(fingers[2:]):
                self.detectionMode = False
                self.activationFrames = 0
            elif gap <= config.PINCH_PRESS:
                self.pressFrames += 1
                if self.pressFrames < config.CONFIRM_FRAMES:
                    self.previousSample = None
                    self.target = (self.plocX, self.plocY)
                    self.filter.reset()
                    return "LOCKED"
                self.pressFrames = 0
                autopy.mouse.toggle(autopy.mouse.Button.LEFT, True)
                self.dragging = True
                self.dragOrigin = (x1, y1)
                self.pressTime = time.monotonic()
                self.target = (self.plocX, self.plocY)
            elif gap >= config.PINCH_AIM:
                if fingers[1]:
                    moving = True
                else:
                    self.detectionMode = False
                    self.activationFrames = 0

        if self.detectionMode and moving:
            now = time.monotonic()
            gain = movement_gain(self.previousSample, x1, y1, now, wCam, hCam)
            margin = config.MOUSE_MARGIN
            left, top, right, bottom = margin, margin, wCam - margin, hCam - margin
            if config.MOUSE_BOUNDS:
                l, t, r, b = config.MOUSE_BOUNDS
                left, top, right, bottom = l * wCam, t * hCam, r * wCam, b * hCam
            sx = self.wScr * config.MOUSE_SENSITIVITY / max(1, right - left)
            sy = self.hScr * config.MOUSE_SENSITIVITY / max(1, bottom - top)

            # Start with the absolute mapping, then scale only movement deltas.
            # Scaling absolute positions would shift a stationary pointer.
            if self.target is None:
                x3, y3 = (x1 - left) * sx, (y1 - top) * sy
            else:
                x3, y3 = self.target
                if self.previousSample is not None:
                    px, py, _ = self.previousSample
                    x3 += (x1 - px) * sx * gain
                    y3 += (y1 - py) * sy * gain
            self.previousSample = (x1, y1, now)
            x3 = max(0, min(self.wScr - 1, x3))
            y3 = max(0, min(self.hScr - 1, y3))
            self.target = x3, y3

            if self.filter.timestamp is None:
                self.filter.update((self.plocX / self.wScr, self.plocY / self.hScr), now - 1 / 30)
            x, y = self.filter.update((x3 / self.wScr, y3 / self.hScr), now)
            self.plocX, self.plocY = x * self.wScr, y * self.hScr
            autopy.mouse.move(self.plocX, self.plocY)
        else:
            self.filter.reset()
            self.previousSample = None
            if self.target is not None:
                self.target = (self.plocX, self.plocY)

        status_text = "IDLE"

        if self.detectionMode:
            if self.dragging:
                status_text = "PRESSED" if self.dragOrigin is not None else "DRAGGING"
            else:
                status_text = "MOVING" if moving else "LOCKED"


        return status_text


if __name__ == "__main__":
    from main import run
    run("mouse")
