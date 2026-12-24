"""Bring both palms close, then spread horizontally to toggle macOS fullscreen."""
import math
import subprocess
import time

import config


def palm_center(hand):
    landmarks = [hand.landmark[i] for i in (0, 5, 9, 13, 17)]
    return sum(p.x for p in landmarks) / 5, sum(p.y for p in landmarks) / 5


def palms_close(hands, width, height):
    # Include vertical separation so stacked hands don't arm fullscreen.
    x1, y1 = palm_center(hands[0])
    x2, y2 = palm_center(hands[1])
    return math.hypot(x1 - x2, (y1 - y2) * height / width) <= config.FULLSCREEN_CLOSE


class Spread:
    def __init__(self):
        self.close_since = None
        self.armed_at = None
        self.cooldown = 0
        self.last_seen = None
        self.wide_frames = 0

    def update(self, distance, now, close=True):
        
        if distance is None or distance < config.FULLSCREEN_WIDE:
            self.wide_frames = 0
        if distance is None:
            self.close_since = None
            if self.last_seen is None or now - self.last_seen >= config.TRACKING_GRACE:
                self.armed_at = None
            return False
        self.last_seen = now
        if now < self.cooldown:
            self.close_since = self.armed_at = None
            return False

        if close and distance <= config.FULLSCREEN_CLOSE:
            if self.close_since is None:
                self.close_since = now
            if now - self.close_since >= config.FULLSCREEN_HOLD:
                self.armed_at = now
            return False
        
        self.close_since = None
        
        if self.armed_at is None or now - self.armed_at > config.FULLSCREEN_TIMEOUT:
            self.armed_at = None
            return False
        
        if distance >= config.FULLSCREEN_WIDE:
            self.wide_frames += 1
            if self.wide_frames < config.CONFIRM_FRAMES:
                return False
            self.wide_frames = 0
            self.armed_at = None
            self.cooldown = now + config.FULLSCREEN_COOLDOWN
            return True
        
        return False


def handle_spread(detector, frame, gesture):
    hands = detector.results.multi_hand_landmarks or []
    distance = None
    close = False
    if len(hands) == 2:
        height, width = frame.shape[:2]
        close = palms_close(hands, width, height)
        distance = abs(palm_center(hands[0])[0] - palm_center(hands[1])[0])

    now = time.monotonic()
    if gesture.update(distance, now, close):
        subprocess.run(["osascript", "-e", 'tell application "System Events" to keystroke "f" using {control down, command down}'])
        
    status = "Bring palms close" if gesture.armed_at is None else "Spread hands"
    
    if distance is None:
        status = "Show both hands"
        
    elif now < gesture.cooldown:
        status = "Fullscreen shortcut sent"
    return status


def main():
    import cv2
    import HandTrackingModule as htm

    detector = htm.handDetector(maxHands=2, detectionCon=config.DETECTION_CONFIDENCE,
                                trackCon=config.TRACKING_CONFIDENCE)
    gesture = Spread()
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Could not read camera")
                break
            frame = detector.findHands(cv2.flip(frame, 1))
            status = handle_spread(detector, frame, gesture)
            cv2.putText(frame, status, (20, 40), cv2.FONT_HERSHEY_SIMPLEX,
                        0.8, (0, 255, 255), 2)
            cv2.imshow("Fullscreen - Q to quit", frame)
            if cv2.waitKey(1) & 255 == ord("q"):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
