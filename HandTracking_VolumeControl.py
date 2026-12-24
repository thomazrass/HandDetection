import cv2
import time
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor

import config


def gesture_volume(gap, previous):
    # Snap to endpoints immediately, smooth intermediate movements.
    if gap <= config.VOLUME_CLOSED:
        return 0, config.VOLUME_CLOSED
    if gap >= config.VOLUME_OPEN:
        return 100, config.VOLUME_OPEN
    if previous is not None:
        gap = (1 - config.VOLUME_ALPHA) * previous + config.VOLUME_ALPHA * gap
    fraction = (gap - config.VOLUME_CLOSED) / (config.VOLUME_OPEN - config.VOLUME_CLOSED)
    step = config.VOLUME_STEP
    return step * round(100 * fraction / step), gap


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
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.systemVol = None
        self.previousGap = None
        self.lastVol = 0
        self.activeFrames = 0
        self.pTimeVol = self.pTimeSys = 0

    def close(self):
        self.worker.shutdown()

    def update(self, img, lmList, detector):
        target = None
        vol = self.lastVol  # fallback

        status = "Show hand"
        if lmList:
            palm = math.dist(lmList[0][1:], lmList[9][1:])
            status = "Show palm to camera"
            if palm >= config.VOLUME_MIN_PALM:
                length, img, _ = detector.findDistance(4, 8, img)
                gap = length / palm
                vol, self.previousGap = gesture_volume(gap, self.previousGap)
                status = f"Gap {gap:.2f} | Raise pinky"
                self.activeFrames = self.activeFrames + 1 if detector.fingersUp()[4] else 0
                if self.activeFrames >= config.CONFIRM_FRAMES:
                    target = vol
                    self.lastVol = vol
                    status = f"Gap {gap:.2f} | Active"
            else:
                self.previousGap = None
        else:
            self.previousGap = None
        volBar = round(400 - 2.5 * vol)

        # Keep only one command in flight so old gestures never queue up.
        now = time.monotonic()
        if self.pending is not None and self.pending.done():
            self.systemVol = self.pending.result()
            self.pending = None

        if self.pending is None:
            if target is not None and target != self.systemVol and now - self.pTimeVol >= config.VOLUME_WRITE_INTERVAL:
                self.pending = self.worker.submit(sync_volume, target)
                self.pTimeVol = self.pTimeSys = now
            elif now - self.pTimeSys >= config.VOLUME_READ_INTERVAL:
                self.pending = self.worker.submit(sync_volume, None)
                self.pTimeSys = now

        # UI
        cv2.putText(img, status, (40, 440), cv2.FONT_HERSHEY_PLAIN, 1.5, (0, 255, 255), 2)
        cv2.rectangle(img, (50, 150), (85, 400), (0, 255, 0), 1)
        cv2.rectangle(img, (50, volBar), (85, 400), (0, 255, 0), cv2.FILLED)

        cv2.putText(img, f'Gesture Volume: {vol}%', (40, 100),
                    cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2)

        displayVol = '--' if self.systemVol is None else f'{self.systemVol}%'
        cv2.putText(img, f'System Volume: {displayVol}', (40, 130),
                    cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 0), 2)


if __name__ == "__main__":
    from main import run
    run("volume")
