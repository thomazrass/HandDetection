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
from ui.desktop import Desktop
from ui.app_icons import app_icon

MODES = ("mouse", "volume", "scroll", "fullscreen", "tracking")


def open_camera():
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
    return cap


def run(only=None, *, desktop=False, show_webcam=True):
    if only is not None and only not in MODES:
        raise ValueError(f"Unknown mode: {only}")

    if only is None:
        for app in config.WHEEL_APPS:
            app_icon(app)

    calibratable = only in (None, "mouse", "volume")
    loaded = calibratable and calibration.load()
    auto_guide = only is None and config.AUTO_CALIBRATE and not loaded
    guide = calibration.Guide() if auto_guide and (not desktop or show_webcam) else None

    with ExitStack() as resources:
        resources.callback(cv2.destroyAllWindows)
        menu = None
        if desktop:
            menu = Desktop(show_webcam)
            resources.callback(menu.close)
        tracking = True
        visible = False
        detector = handDetector(
            maxHands=1 if only in ("mouse", "volume", "scroll") else 2,
            detectionCon=config.VOLUME_ONLY_CONFIDENCE if only == "volume" else config.DETECTION_CONFIDENCE,
            trackCon=config.TRACKING_CONFIDENCE,
        )
        resources.callback(detector.hands.close)
        camera = resources.enter_context(ExitStack())
        cap = open_camera()
        camera.callback(cap.release)

        previous = time.monotonic()
        session = Session(only, previous)
        resources.callback(session.close)

        while True:
            if menu:
                command = menu.command(0 if tracking else 0.1)
                if command == "quit":
                    break
                if command == "pause":
                    session.reset(time.monotonic())
                    camera.close()
                    tracking = False
                    guide = None
                    menu.display(None)
                elif command == "resume" and not tracking:
                    cap = open_camera()
                    camera.callback(cap.release)
                    previous = time.monotonic()
                    session.reset(previous)
                    tracking = True
                elif command in ("show", "hide"):
                    show_webcam = command == "show"
                    if not show_webcam:
                        guide = None
                elif command == "calibrate" and tracking and calibratable:
                    session.reset(time.monotonic())
                    guide = calibration.Guide()

                if visible and (not tracking or not (show_webcam or guide)):
                    cv2.destroyWindow(preview.WINDOW)
                    cv2.waitKey(1)
                    visible = False
                if not tracking:
                    continue

            ok, frame = cap.read()
            if not ok:
                print("Could not read camera")
                break

            if only != "tracking":
                frame = cv2.flip(frame, 1)
            visible = menu is None or show_webcam or guide is not None
            frame = detector.findHands(frame) if visible else detector.findHands(frame, draw=False)
            height, width = frame.shape[:2]
            now = time.monotonic()
            count, index = select_controls(detector.results, width, height, session.spread, now)
            points, fingers = [], []
            if count == 1 or (only == "tracking" and count):
                points, _ = detector.findPosition(frame, handNo=index or 0, drawLandmarks=False)
                fingers = detector.fingersUp()

            if guide is not None:
                if menu:
                    menu.display(None)
                prompt, done = guide.update(points, width, height, now)
                key = preview.show_guide(frame, prompt, done)
                if done or key == ord("s"):
                    guide = None
            else:
                status = session.update(frame, detector, count, points, fingers, now)
                if menu:
                    menu.display(session.overlay)
                key = preview.show(frame, status, 1 / max(now - previous, 0.0001)) if visible else -1

            previous = now
            if key == ord("q"):
                break
            if key == ord("c") and calibratable:
                session.reset(now)
                guide = calibration.Guide()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, help="Run just one controller")
    windows = parser.add_mutually_exclusive_group()
    windows.add_argument("--background", action="store_true", help="Start with webcam hidden")
    windows.add_argument("--preview", action="store_true", help="Start with webcam visible")
    windows.add_argument("--preview-only", action="store_true", help="Disable the native desktop helper")
    args = parser.parse_args()
    if args.mode and args.background:
        parser.error("--background requires combined mode")
    desktop = args.mode is None and not args.preview_only and (config.DESKTOP_OVERLAY or args.background)
    run(args.mode, desktop=desktop, show_webcam=args.preview or (config.SHOW_WEBCAM and not args.background))
