"""OpenCV preview and keyboard input shared by all camera modes."""
import cv2

WINDOW = "Hand controls - Q to quit"


def show(frame, status, fps):
    cv2.putText(frame, f"{status}   {fps:.0f} FPS", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2)
    cv2.imshow(WINDOW, frame)
    return cv2.waitKey(1) & 255


def show_guide(frame, prompt, done):
    width = frame.shape[1]
    cv2.rectangle(frame, (0, 0), (width, 85), (25, 25, 25), cv2.FILLED)
    for text, baseline in [(prompt, 32), ("Hold still   |   S skip   C restart   Q quit", 66)]:
        cv2.putText(frame, text, (12, baseline), cv2.FONT_HERSHEY_SIMPLEX,
                    min(0.62, width / 1050), (0, 255, 255), 2)
    cv2.imshow(WINDOW, frame)
    return cv2.waitKey(700 if done else 1) & 255
