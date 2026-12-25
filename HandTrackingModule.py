"""Compatibility entry point for the hand tracking demo."""
from core.tracking import handDetector
from core.gestures import confident_fingers

if __name__ == "__main__":
    from main import run
    run("tracking")
