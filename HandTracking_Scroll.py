"""Move straight index and middle fingers vertically to scroll on macOS."""
import ctypes as c
import math
import time

import config


def scroll_position(points, height):
    """Return average finger height for a two-finger pose pointing up or down."""
    if len(points) != 21:
        return None

    palm = math.dist(points[0][1:], points[9][1:])
    if palm < config.MOUSE_MIN_PALM:
        return None

    def direction(base):
        # A straight finger spans nearly the full length of its three bones.
        joints = [points[i][1:] for i in range(base, base + 4)]
        length = sum(math.dist(a, b) for a, b in zip(joints, joints[1:]))
        reach = math.dist(joints[0], joints[-1])
        dy = joints[-1][1] - joints[0][1]
        # Allow a slight bend when reaching down toward the bottom of the frame.
        straightness = 0.86 if base in (5, 9) and dy > 0 else 0.92
        if reach < straightness * length or abs(dy) < max(0.25 * palm, 0.5 * reach):
            return 0
        return 1 if dy > 0 else -1

    index = direction(5)
    if not index or direction(9) != index:
        return None
    if direction(13) == index or direction(17) == index:
        return None

    # Movement determines scroll direction independently of finger orientation.
    # Average across the last three joints to reduce fingertip recoil.
    return sum(points[i][2] for i in (6, 7, 8, 10, 11, 12)) / (6 * height)


def make_scroll():
    
    # Use native macOS events without installing a Python bridge.
    cg = c.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cf = c.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    create = cg.CGEventCreateScrollWheelEvent
    create.argtypes = [c.c_void_p, c.c_uint32, c.c_uint32, c.c_int32]
    create.restype = c.c_void_p
    cg.CGEventPost.argtypes = [c.c_uint32, c.c_void_p]
    cg.CGEventPost.restype = None
    cf.CFRelease.argtypes = [c.c_void_p]
    cf.CFRelease.restype = None

    def scroll(amount):
        event = create(None, 0, 1, amount)  # pixel units, vertical axis
        if event:
            cg.CGEventPost(0, event)
            cf.CFRelease(event)

    return scroll


class InertialScroll:
    """Return signed pixel deltas for a two-finger position or a released gesture."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.glide_until = None
        self.stroke_end = None
        self.pending = None
        self.anchor = None
        self.last_time = None
        self.velocity = 0.0
        self.fraction = 0.0

    def route(self, mode, detected, y, now, mouse_pressed=False):
        # A folded hand and a raised index both select mouse mode on release.
        # Let the flick coast across that transition and brief tracking gaps.
        if mouse_pressed or mode in ("volume", "fullscreen") or detected == "fullscreen":
            self.reset()
            return 0
        if self.glide_until is not None and now < self.glide_until:
            self.pending = None
            return self.update(y if mode == "scroll" else None, now)

        # Remember the start of a flick without emitting unconfirmed events.
        if mode is None and detected == "scroll" and y is not None:
            if self.pending is None:
                self.pending = (y, now)
            return 0
        if mode == "scroll" and self.pending is not None:
            start, timestamp = self.pending
            self.reset()
            self.update(start, timestamp)
        self.pending = None
        return self.update(y if mode == "scroll" else None, now)

    def update(self, y, now):
        dt = now - self.last_time if self.last_time is not None else 0
        if not 0 < dt <= config.SCROLL_SAMPLE_TIMEOUT:
            self.reset()
        self.last_time = now
        decay = config.SCROLL_DECAY
        factor = math.exp(-dt / decay) if decay > 0 else 0.0

        if self.glide_until is not None and now < self.glide_until:
            # A brief hesitation can look like a release. Resume only if the
            # same stroke keeps moving forward, never on its return motion.
            if y is None:
                self.stroke_end = None
            if self.stroke_end is not None:
                last_y, stopped_at = self.stroke_end
                forward = (last_y - y) * config.SCROLL_SPEED * self.velocity > 0
                if (forward and now - stopped_at <= config.SCROLL_RESUME_WINDOW
                        and abs(last_y - y) >= config.SCROLL_DEADZONE):
                    self.anchor = last_y
                    self.glide_until = None
                elif abs(last_y - y) > config.SCROLL_REVERSE_MARGIN:
                    self.stroke_end = None
            if self.glide_until is not None:
                y = None

        if y is not None:
            self.glide_until = None
            # Touching down again brakes the previous flick.
            if self.anchor is None or abs(self.anchor - y) > config.SCROLL_MAX_JUMP:
                self.anchor = y
                self.velocity = self.fraction = 0.0
                return 0

            delta = self.anchor - y
            # Ignore small backwards twitches while a fast stroke is active.
            reversing = delta * config.SCROLL_SPEED * self.velocity < 0
            threshold = config.SCROLL_REVERSE_MARGIN if reversing else config.SCROLL_DEADZONE
            if abs(delta) >= threshold:
                self.anchor = y
                steps = max(-config.SCROLL_MAX_STEPS,
                            min(config.SCROLL_MAX_STEPS, delta / config.SCROLL_STEP))
                pixels = steps * config.SCROLL_SPEED
                speed = delta * config.SCROLL_SPEED / (config.SCROLL_STEP * dt)
                limit = abs(config.SCROLL_SPEED) * config.SCROLL_MAX_STEPS * 30
                speed = max(-limit, min(limit, speed))
                if pixels * self.velocity < 0:
                    self.fraction = self.velocity = 0.0

                # Retain a decaying peak through the slower end of a flick.
                self.velocity *= factor
                if abs(speed) >= max(config.SCROLL_FLICK_SPEED, abs(self.velocity)):
                    self.velocity = speed
                return self._pixels(pixels)
        else:
            self.anchor = None

        # Integrate exponential decay over the actual frame interval.
        if decay <= 0 or abs(self.velocity) <= config.SCROLL_STOP_SPEED:
            self.velocity = 0.0
            return 0
        # Start the timer once per glide. Discard the old anchor so the return
        # stroke cannot become a large jump when input resumes.
        if self.glide_until is None:
            self.stroke_end = (self.anchor, now) if self.anchor is not None else None
            self.glide_until = now + config.SCROLL_GLIDE_COOLDOWN
            if config.SCROLL_GLIDE_COOLDOWN > 0:
                self.anchor = None
        pixels = self.velocity * decay * (1 - factor)
        self.velocity *= factor
        # Scale the output only so resuming a stroke cannot compound the boost.
        return self._pixels(pixels, config.SCROLL_GLIDE_GAIN)

    def _pixels(self, distance, gain=1.0):
        distance *= gain
        limit = abs(config.SCROLL_SPEED) * config.SCROLL_MAX_STEPS * gain
        distance = max(-limit, min(limit, distance + self.fraction))
        amount = round(distance)
        self.fraction = distance - amount
        return amount


def main():
    import cv2
    import HandTrackingModule as htm

    scroll = make_scroll()
    detector = htm.handDetector(maxHands=1, detectionCon=config.DETECTION_CONFIDENCE,
                                trackCon=config.TRACKING_CONFIDENCE)
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    inertia = InertialScroll()
    
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
        while True:
            ok, frame = cap.read()
            
            if not ok:
                print("Could not read camera")
                break
            
            frame = detector.findHands(cv2.flip(frame, 1))
            points, _ = detector.findPosition(frame, drawLandmarks=False)
            y = scroll_position(points, frame.shape[0])
            pixels = inertia.update(y, time.monotonic())
            if pixels:
                scroll(pixels)

            status = "Point two fingers up or down" if y is None else "Scrolling"
            if inertia.glide_until is not None and pixels:
                status = "Gliding"

            cv2.putText(frame, status, (20, 40), cv2.FONT_HERSHEY_SIMPLEX,
                        0.8, (0, 255, 255), 2)
            cv2.imshow("Scroll - Q to quit", frame)
            if cv2.waitKey(1) & 255 == ord("q"):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
