"""Shared gesture settings. Save and restart the controller to apply changes.
All times are in seconds unless labeled as frames.
"""

# Combined mode starts the macOS menu and overlay. Toggle the preview in its menu.
DESKTOP_OVERLAY = True
SHOW_WEBCAM = True

# Camera and hand tracking
CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
DETECTION_CONFIDENCE = 0.5
TRACKING_CONFIDENCE = 0.5
VOLUME_ONLY_CONFIDENCE = 0.7  # Standalone volume controller
SWITCH_FRAMES = 3  # Consecutive frames before main.py changes modes

TRACKING_GRACE = 0.15  # Seconds to freeze controls before clearing a lost gesture
FINGER_MARGIN = 0.06  # Minimum tip-to-joint vertical separation in palm lengths
CONFIRM_FRAMES = 2  # Confirm pinch presses, open palm and wide spreads

# Wheel applications clockwise from 12 o'clock (six macOS app names).
WHEEL_APPS = ("Microsoft Edge", "Visual Studio Code", "Spotify",
              "Finder", "WhatsApp", "Activity Monitor")

# Mouse movement
SLOW_GAIN = 0.65  # Cursor travel multiplier at or below SLOW_SPEED
FAST_GAIN = 1.45  # Cursor travel multiplier at or above FAST_SPEED
MOUSE_SENSITIVITY = 1.2
MOUSE_MARGIN = 120  # Camera pixels on each edge, below half the shorter dimension
MOUSE_ACTIVATION_FRAMES = 3  # Open pinch frames after entering mouse mode
MOUSE_MIN_PALM = 25  # Minimum wrist-to-middle-knuckle length in pixels
SLOW_SPEED = 90  # Pixels per second at a 640 x 480 reference resolution
FAST_SPEED = 600
# One Euro filter. Cutoffs are in Hz, speed is in screen lengths per second.
EURO_MIN_CUTOFF = 1.2  # Lower for steadier precision movement
EURO_BETA = 5.0  # Higher for less delay on fast movements
EURO_D_CUTOFF = 1.0  # Velocity smoothing
MOUSE_SAMPLE_TIMEOUT = 0.2

# Mouse pinch gaps are multiples of wrist-to-middle-knuckle length.
# Keep press < release < aim.
PINCH_PRESS = 0.30
PINCH_RELEASE = 0.50
PINCH_AIM = 0.65
RIGHT_PRESS = 0.26  # Thumb-to-middle gap in palm lengths
RIGHT_RELEASE = 0.45  # Open past this distance to allow another right-click
DRAG_DEADZONE = 9  # Camera pixels before a held click becomes a drag

# Scrolling
SCROLL_SPEED = 22  # Screen pixels per step. Use a negative value to reverse.
SCROLL_STEP = 0.018  # Fraction of frame height per step
SCROLL_MAX_JUMP = 0.25  # Ignore larger jumps as tracking errors
SCROLL_MAX_STEPS = 5  # Limit per frame

SCROLL_SAMPLE_TIMEOUT = 0.2  # Reset after a frame stall
SCROLL_DEADZONE = 0.005  # Fraction of image height to ignore as jitter
SCROLL_FLICK_SPEED = 320  # Minimum screen pixels/second to start a glide
SCROLL_RESUME_WINDOW = 0.12  # Continue a stroke after a brief hesitation
SCROLL_REVERSE_MARGIN = 0.025  # Minimum reverse movement as a fraction of height
SCROLL_GLIDE_COOLDOWN = 0.35  # Seconds to ignore finger recoil after gliding starts
SCROLL_GLIDE_GAIN = 1.5  # Speed multiplier during inertia only
SCROLL_DECAY = 0.70  # Seconds to decay to 37% speed. Zero disables inertia.
SCROLL_STOP_SPEED = 30  # End the glide below this many pixels/second

# Volume
VOLUME_ARM_HOLD = 0.35  # Seconds to hold the open palm steady
VOLUME_STILL_DEGREES = 6  # Maximum rotation during the hold
VOLUME_ARM_DEGREES = 15  # Turn either way after the hold to reveal the dial
VOLUME_START_FINGERS = 4  # Required throughout gesture confirmation
VOLUME_HOLD_FINGERS = 3  # Required after confirmation, including the thumb in the count
VOLUME_DEGREES_PER_STEP = 6  # Clockwise rotation per volume increment
VOLUME_MIN_PALM = 30  # Camera pixels
VOLUME_ALPHA = 0.30  # Weight of the latest measurement
VOLUME_STEP = 5  # Percentage points, choose a divisor of 100
VOLUME_WRITE_INTERVAL = 0.08
VOLUME_READ_INTERVAL = 0.5

# Fullscreen distances are fractions of camera frame width.
FULLSCREEN_CLOSE = 0.32
FULLSCREEN_WIDE = 0.62
FULLSCREEN_HOLD = 0.2  # Hold close to arm
FULLSCREEN_TIMEOUT = 2.5  # Time allowed to spread
FULLSCREEN_COOLDOWN = 1.2

# Calibration overrides mouse pinch gaps and margins at runtime.
AUTO_CALIBRATE = True  # Show the guide on first launch of main.py
CALIBRATION_HOLD = 0.7  # Seconds of stable samples per pose
MOUSE_BOUNDS = None  # Calibrated left, top, right, bottom as frame fractions
