"""Run all gesture controls or one standalone mode with a shared camera loop."""
import argparse
from contextlib import ExitStack
import time

import cv2

import config
from controllers.session import Session
from core import calibration
from core.gestures import select_controls
from core.tracking import handDetector
from ui import preview
from ui.app_icons import app_icon

MODES = ("mouse", "volume", "scroll", "fullscreen", "tracking")


def run(only=None):
    if only is not None and only not in MODES:
        raise ValueError(f"Unknown mode: {only}")

    if only is None:
        for app in config.WHEEL_APPS:
            app_icon(app)

    calibratable = only in (None, "mouse", "volume")
    loaded = calibratable and calibration.load()
    guide = calibration.Guide() if only is None and config.AUTO_CALIBRATE and not loaded else None

    with ExitStack() as resources:
        resources.callback(cv2.destroyAllWindows)
        detector = handDetector(
            maxHands=1 if only in ("mouse", "volume", "scroll") else 2,
            detectionCon=config.VOLUME_ONLY_CONFIDENCE if only == "volume" else config.DETECTION_CONFIDENCE,
            trackCon=config.TRACKING_CONFIDENCE,
        )
        resources.callback(detector.hands.close)
        cap = cv2.VideoCapture(config.CAMERA_INDEX)
        resources.callback(cap.release)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)

        previous = time.monotonic()
        session = Session(only, previous)
        resources.callback(session.close)

        while True:
            ok, frame = cap.read()
            if not ok:
                print("Could not read camera")
                break

            if only != "tracking":
                frame = cv2.flip(frame, 1)
            frame = detector.findHands(frame)
            height, width = frame.shape[:2]
            now = time.monotonic()
            count, index = select_controls(detector.results, width, height, session.spread, now)
            points, fingers = [], []
            if count == 1 or (only == "tracking" and count):
                points, _ = detector.findPosition(frame, handNo=index or 0, drawLandmarks=False)
                fingers = detector.fingersUp()

            if guide is not None:
                prompt, done = guide.update(points, width, height, now)
                key = preview.show_guide(frame, prompt, done)
                if done or key == ord("s"):
                    guide = None
            else:
                status = session.update(frame, detector, count, points, fingers, now)
                key = preview.show(frame, status, 1 / max(now - previous, 0.0001))

            previous = now
            if key == ord("q"):
                break
            if key == ord("c") and calibratable:
                session.reset(now)
                guide = calibration.Guide()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, help="Run just one controller")
    run(parser.parse_args().mode)
