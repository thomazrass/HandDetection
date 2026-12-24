"""Run all gestures with one camera and one MediaPipe pass per frame."""
import math
import time
import cv2
import HandTracking_FullScreen as fullscreen
import HandTracking_Scroll as scrolling

import config
import calibration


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
    if armed or fullscreen.palms_close(hands, width, height):
        return 2, None

    # MediaPipe's handedness labels match the mirrored input, even with crossed arms.
    labels = results.multi_handedness or []
    if len(labels) == 2 and all(hand.classification for hand in labels):
        right = [i for i, hand in enumerate(labels) if hand.classification[0].label == "Right"]
        if len(right) == 1:
            return 1, right[0]

    # Ambiguous labels: use the palm on the right of the mirrored preview.
    return 1, max(range(2), key=lambda i: fullscreen.palm_center(hands[i])[0])


def choose_mode(count, fingers, scroll_y=None):
    if count == 2:
        return "fullscreen"
    if not fingers:
        return "idle"
    if scroll_y is not None:
        return "scroll"
    if fingers[2:] == [0, 0, 1]:
        return "volume"
    if not any(fingers[2:]):
        return "mouse"
    return "idle"

def run(only=None):
    import HandTrackingModule as htm

    mouse = volume = None
    
    if only in (None, "mouse"):
        from HandTracking_MouseControl import Mouse
        mouse = Mouse()
        
    if only in (None, "volume"):
        from HandTracking_VolumeControl import Volume
        volume = Volume()

    loaded = calibration.load()
    guide = calibration.Guide() if only is None and config.AUTO_CALIBRATE and not loaded else None
    modes = ModeFilter()
    spread = fullscreen.Spread()
    scroll = scrolling.make_scroll() if only is None else None
    inertia = scrolling.InertialScroll()
    detector = htm.handDetector(maxHands=1 if only else 2,
                                detectionCon=config.VOLUME_ONLY_CONFIDENCE if only == "volume" else config.DETECTION_CONFIDENCE,
                                trackCon=config.TRACKING_CONFIDENCE)
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    previous = time.monotonic()
    lastReliable = previous
    paused = False
    
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
        while True:
            ok, frame = cap.read()
            
            if not ok:
                print("Could not read camera")
                break
            
            frame = detector.findHands(cv2.flip(frame, 1))
            height, width = frame.shape[:2]
            now = time.monotonic()
            count, hand_index = select_controls(detector.results, width, height, spread, now)
            points, fingers = [], []
            if count == 1:
                points, _ = detector.findPosition(frame, handNo=hand_index, drawLandmarks=False)
                fingers = detector.fingersUp()

            if guide is not None:
                prompt, done = guide.update(points, width, height, now)
                cv2.rectangle(frame, (0, 0), (width, 85), (25, 25, 25), cv2.FILLED)
                for text, baseline in [(prompt, 32), ("Hold still   |   S skip   C restart   Q quit", 66)]:
                    cv2.putText(frame, text, (12, baseline), cv2.FONT_HERSHEY_SIMPLEX,
                                min(0.62, width / 1050), (0, 255, 255), 2)
                cv2.imshow("Hand controls - Q to quit", frame)
                key = cv2.waitKey(700 if done else 1) & 255
                if key == ord("q"):
                    break
                if key == ord("c"):
                    guide = calibration.Guide()
                elif done or key == ord("s"):
                    guide = None
                previous = lastReliable = time.monotonic()
                continue

            scroll_y = scrolling.scroll_position(points, height) if only is None else None
            # A bent middle finger may cross the normal up/down threshold mid-pinch.
            right_pose = bool(mouse and count == 1 and mouse.detectionMode
                              and mouse.right_pose(points, fingers))
            detected = "mouse" if right_pose else only or choose_mode(count, fingers, scroll_y)
            reliable = count == 2
            if count == 1:
                # The index can bend naturally during a pinch.
                tips = (16, 20) if right_pose else (12, 16, 20)
                if only == "volume":
                    tips = (20,)
                reliable = detected == "scroll" or htm.confident_fingers(points, tips)
                if reliable and detected in ("mouse", "volume"):
                    minimum = config.MOUSE_MIN_PALM if detected == "mouse" else config.VOLUME_MIN_PALM
                    reliable = math.dist(points[0][1:], points[9][1:]) >= minimum

            # Expire a dropout even if the first recovered frame arrives late.
            if paused and now - lastReliable >= config.TRACKING_GRACE:
                if mouse:
                    mouse.reset()
                if volume:
                    volume.previousGap = None
                if modes.candidate is None:
                    modes.update("idle", 0)
            if not reliable:
                modes.candidate = None
                modes.frames = 0
                mode = None if now - lastReliable < config.TRACKING_GRACE else "idle"
                if mode == "idle":
                    modes.update("idle", 0)
            else:
                mode = only or modes.update(detected, count)
                if mode is not None:
                    lastReliable = now


            paused = mode is None
            if paused:
                if mouse:
                    mouse.pause()
                if volume:
                    volume.activeFrames = 0
            if mode is not None and (mode != "mouse" or not points):
                if mouse:
                    mouse.reset()
            if mode not in (None, "volume") and volume:
                volume.activeFrames = 0
                volume.previousGap = None
            if mode != "fullscreen":
                spread.update(None, now)

            status = "Idle"
            
            if mode is None:
                status = "Tracking paused" if not reliable else modes.active.capitalize()
            elif mode == "fullscreen":
                status = fullscreen.handle_spread(detector, frame, spread)
            elif mode == "volume":
                volume.update(frame, points, detector)
                status = "Volume"
            elif mode == "scroll":
                status = "Scroll"
            elif mode == "mouse" and points:
                status = "Mouse " + mouse.update(points, fingers, width, height)

            if scroll is not None:
                clicking = mouse.dragging or mouse.pressFrames > 0 or right_pose
                pixels = inertia.route(mode, detected, scroll_y, now, clicking)
                if pixels:
                    scroll(pixels)
                    if inertia.glide_until is not None:
                        status = "Gliding"

            fps = 1 / max(now - previous, 0.0001)
            previous = now
            cv2.putText(frame, f"{status}   {fps:.0f} FPS", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2)
            cv2.imshow("Hand controls - Q to quit", frame)
            key = cv2.waitKey(1) & 255
            if key == ord("q"):
                break
            if key == ord("c"):
                if mouse:
                    mouse.reset()
                if volume:
                    volume.activeFrames = 0
                    volume.previousGap = None
                modes = ModeFilter()
                spread = fullscreen.Spread()
                inertia.reset()
                paused = False
                guide = calibration.Guide()
    finally:
        if mouse:
            mouse.reset()
            
        cap.release()
        cv2.destroyAllWindows()
        detector.hands.close()
        
        if volume:
            volume.close()


if __name__ == "__main__":
    run()
