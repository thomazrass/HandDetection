"""Move raised index and middle fingers vertically to scroll on macOS."""
import ctypes as c

import config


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


def movement(anchor, y):
    if y is None or anchor is None or abs(anchor - y) > config.SCROLL_MAX_JUMP:
        return y, 0
    
    steps = int((anchor - y) / config.SCROLL_STEP)
    return anchor - steps * config.SCROLL_STEP, max(-config.SCROLL_MAX_STEPS, min(config.SCROLL_MAX_STEPS, steps))


def main():
    import cv2
    import HandTrackingModule as htm

    scroll = make_scroll()
    detector = htm.handDetector(maxHands=1, detectionCon=config.DETECTION_CONFIDENCE,
                                trackCon=config.TRACKING_CONFIDENCE)
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    anchor = None
    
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
            y = None
            
            if htm.confident_fingers(points, (8, 12, 16, 20)) and detector.fingersUp()[1:] == [1, 1, 0, 0]:
                y = (points[8][2] + points[12][2]) / (2 * frame.shape[0])
            
            anchor, steps = movement(anchor, y)
            
            if steps:
                scroll(steps * config.SCROLL_SPEED)
            
            status = "Raise index and middle fingers" if y is None else "Scrolling"
            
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
