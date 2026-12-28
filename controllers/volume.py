import cv2
import time
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor

import config
from ui.volume_dial import VolumeDial


def palm_angle(points, active=False):
    """Clockwise degrees from upright, or None when the hand isn't open."""
    if len(points) != 21:
        return None
    wrist = points[0][1:]
    palm = math.dist(wrist, points[9][1:])
    if palm < config.VOLUME_MIN_PALM:
        return None

    # Measure rotation from the palm so moving the thumb alone can't change volume.
    x = sum(points[i][1] for i in (5, 9, 13, 17)) / 4 - wrist[0]
    y = sum(points[i][2] for i in (5, 9, 13, 17)) / 4 - wrist[1]

    # The thumb extends sideways. Check its reach away from the palm center
    # rather than comparing its height to the other fingers.
    center = (wrist[0] + x / 2, wrist[1] + y / 2)
    thumb_base, thumb_joint, thumb_tip = (points[i][1:] for i in (2, 3, 4))
    thumb_open = (
        math.dist(thumb_tip, thumb_base) >= 0.30 * palm
        and math.dist(center, thumb_tip) >= math.dist(center, thumb_joint) + 0.06 * palm
        and math.dist(center, thumb_tip) >= 0.55 * palm
    )

    # Count all five digits, including the thumb.
    extended = int(thumb_open)
    for base in (5, 9, 13, 17):
        knuckle, joint, tip = (points[i][1:] for i in (base, base + 1, base + 3))
        reach = math.dist(wrist, tip)
        if reach >= math.dist(wrist, knuckle) + 0.22 * palm and reach >= math.dist(wrist, joint):
            extended += 1

    # Hysteresis: a relaxed pose can maintain a confirmed gesture.
    required = config.VOLUME_HOLD_FINGERS if active else config.VOLUME_START_FINGERS
    if extended < required:
        return None
    return math.degrees(math.atan2(x, -y))


class VolumeActivation:
    """Require a steady palm followed by a deliberate turn before showing the dial."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.last_seen = None
        self.ready = False
        self.engaged = False

    def update(self, angle, now):
        
        if angle is None:
            self.reset()
            return False
        
        if self.last_seen is None or now - self.last_seen >= config.TRACKING_GRACE:
            self.reset()
            self.reference = angle
            self.since = now
        
        self.last_seen = now
        turn = abs((angle - self.reference + 180) % 360 - 180)
        
        if not self.ready:
            if turn > config.VOLUME_STILL_DEGREES:
                self.reference = angle
                self.since = now
            elif now - self.since >= config.VOLUME_ARM_HOLD:
                self.ready = True
                self.reference = angle
        
        elif turn >= config.VOLUME_ARM_DEGREES:
            self.engaged = True
            
        return self.engaged


class Rotation:
    def __init__(self, angle, volume):
        self.angle = angle
        self.value = self.filtered = self.target = volume

    def update(self, angle):
        # Take the short path across the -180/180 degree boundary.
        delta = (angle - self.angle + 180) % 360 - 180
        self.angle = angle
        step = config.VOLUME_STEP
        self.value = max(0, min(100, self.value + delta * step / config.VOLUME_DEGREES_PER_STEP))
        self.filtered += config.VOLUME_ALPHA * (self.value - self.filtered)
        if self.value in (0, 100):
            self.filtered = self.value
        # Stay at the exact starting volume until a deliberate turn.
        if abs(self.filtered - self.target) >= 0.65 * step or self.filtered in (0, 100):
            self.target = step * round(self.filtered / step)
        return self.target


def sync_volume(target):
    script = "output volume of (get volume settings)"
    if target is not None:
        script = f"set volume output volume {target}\n" + script
    try:
        result = subprocess.run(
            ["osascript", "-e", script], capture_output=True, text=True,
            check=True, timeout=2
        )
        return int(result.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None



class Volume:
    def __init__(self):
        self.dial = VolumeDial()
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.systemVol = None
        self.rotation = None
        self.lastVol = 0
        self.activeFrames = 0
        self.pTimeVol = self.pTimeSys = 0

    @property
    def active(self):
        # Confirmation depends on the gesture, independent of the macOS read.
        return self.activeFrames >= config.CONFIRM_FRAMES

    def close(self):
        self.worker.shutdown()

    def reset(self):
        self.dial.center = None
        self.activeFrames = 0
        self.rotation = None

    def update(self, img, angle, points=None):
        now = time.monotonic()
        if self.pending is not None and self.pending.done():
            self.systemVol = self.pending.result()
            self.pending = None

        target = None
        if angle is None:
            self.reset()
        else:
            self.activeFrames += 1

            # Read the current Mac setting on each new gesture, including
            # changes made with the keyboard while another mode was active.
            if self.activeFrames == 1:
                self.start_angle = angle
                self.systemVol = None
                self.pTimeSys = -math.inf

            if self.active and self.systemVol is not None:

                if self.rotation is None:
                    self.rotation = Rotation(self.start_angle, self.systemVol)

                target = self.rotation.update(angle)
                self.lastVol = target

        # Keep only one command in flight so old gestures never queue up.
        if self.pending is None:

            if target is not None and target != self.systemVol and now - self.pTimeVol >= config.VOLUME_WRITE_INTERVAL:
                self.pending = self.worker.submit(sync_volume, target)
                self.pTimeVol = self.pTimeSys = now

            elif now - self.pTimeSys >= config.VOLUME_READ_INTERVAL:
                self.pending = self.worker.submit(sync_volume, None)
                self.pTimeSys = now

        if angle is not None:
            self.dial.draw(img, points, angle, target, self.systemVol)
            x, y = self.dial.center
            return dict(x=x/img.shape[1], y=y/img.shape[0], angle=angle,
                        level=target if target is not None else self.systemVol)
        else:
            cv2.putText(img, "Open palm toward camera", (40, 440),
                        cv2.FONT_HERSHEY_PLAIN, 1.5, (0, 255, 255), 2)
