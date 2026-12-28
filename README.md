# HandDetection — Vision-Based Motion Controls

A real-time, touchless desktop control system that uses computer vision to translate hand gestures into operating system interactions through a standard webcam.

Built using Python, OpenCV and MediaPipe, the application combines hand landmark tracking, geometric gesture recognition, adaptive signal filtering and native macOS integration to provide an alternative to traditional mouse and keyboard inputs.

## Features

| Feature | Description |
| --- | --- |
| Mouse Control | Move the cursor using hand movements with adaptive sensitivity. |
| Clicking | Perform left and right clicks using finger gestures. |
| Drag and Drop | Select and move on-screen elements using pinch gestures. |
| Inertial Scrolling | Scroll using two-finger movements with momentum-based deceleration. |
| Volume Control | Adjust system volume by rotating an open palm. |
| Fullscreen Control | Toggle fullscreen mode using a two-handed spreading gesture. |
| Gesture Wheel | Display a contextual control wheel using an OK gesture (in development). |
| Calibration | Personalize gesture thresholds and cursor mapping through guided calibration. |

## Technical Implementation

### Hand Tracking and Gesture Recognition

MediaPipe extracts 21 landmarks per hand from a real-time webcam feed. Geometric relationships between landmarks are used to identify hand poses, detect gestures and determine the active control mode.

Palm-relative measurements help accommodate differences in hand size and distance from the camera.

### Adaptive Cursor Filtering

Cursor movement is processed using a two-dimensional One Euro filter, which dynamically adjusts its smoothing strength based on movement velocity.

This reduces jitter during slow movements while maintaining responsiveness during faster movements.

The mouse controller also incorporates velocity-dependent movement gain, allowing precise cursor positioning and rapid movement across the screen.

### Inertial Scrolling

Scrolling incorporates velocity estimation and exponential decay to simulate momentum-based scrolling.

The implementation accounts for:

- Variable frame intervals
- Movement dead zones
- Direction changes
- Gesture release
- Fractional pixel accumulation
- Brief interruptions in hand tracking

### Gesture State Management

A centralized session controller coordinates gesture recognition and transitions between control modes.

Reliability mechanisms include:

- Multi-frame gesture confirmation
- Hysteresis thresholds
- Gesture cooldowns
- Movement dead zones
- Tracking-loss recovery
- Cursor reanchoring
- Ambiguous gesture rejection

These mechanisms help prevent unintended actions and improve interaction stability.

### Asynchronous System Integration

System volume operations are executed through a background worker to avoid blocking the camera-processing pipeline.

Pending operations are limited to prevent outdated commands from accumulating.

Native macOS scroll events are generated through the CoreGraphics framework, while AppleScript is used for volume and fullscreen interactions.

## macOS desktop controls

Combined mode adds a hand icon to the menu bar and a click-through overlay
on the primary display. The first launch builds a small AppKit helper using
Swift from Xcode or the Command Line Tools. The helper receives only display
values, including app names and paths. Camera frames stay in Python.

- **Show Webcam** toggles the preview while gestures continue working.
- **Enable Tracking** turns gesture control on or off. Turning it off releases
  the camera, clears pending gestures and hides both windows.
- **Calibrate** temporarily shows the guide even if the preview is hidden.
- **Quit Hand Controls** stops tracking and exits both processes.

Use `python3 main.py --background` to start hidden and skip the automatic
calibration guide. Use `--preview` to start visible or `--preview-only` for
the original OpenCV interface without Swift. Standalone modes keep that
original interface. Change `SHOW_WEBCAM` and `DESKTOP_OVERLAY` in `config.py`
for future launches. Menu changes apply to the current session.

## Volume

Hold an open palm steady for 0.35 seconds. When the preview says “Turn wrist
for volume”, rotate about 15 degrees either way to show the dial. Continue
turning to adjust volume. The initial turn leaves the volume unchanged.

## App wheel

The wheel uses Pillow to read icons from installed macOS app bundles. If an
icon is unavailable, the wheel displays the app's first letter.

In combined mode, touch thumb to index with the other three fingers extended.
Move the pinch into a blue sector and check the app name in the preview.
Separate thumb and index for two frames while keeping the other fingers extended
to open that app. To cancel, move back to the center until the highlight clears
before releasing. Losing tracking cancels the pending selection.

Edit the six names in `WHEEL_APPS` in `config.py` and restart to customize the
wheel. The order runs clockwise from the top at 12, 2, 4, 6, 8 and 10 o'clock.


### User Calibration

A guided calibration process collects normalized measurements of the user's hand gestures and comfortable movement range.

Median-based sampling reduces the influence of landmark jitter during calibration.

Calibration profiles are stored locally and reused across sessions.

## Architecture

```text
Webcam
   |
   v
Hand Landmark Detection
   |
   v
Gesture Recognition
   |
   v
Session Controller
   |
   +-- Mouse Controller
   +-- Scroll Controller
   +-- Volume Controller
   +-- Fullscreen Controller
   |
   v
Operating System Interaction
```

The application separates computer vision processing, gesture recognition, controller state management, operating system interactions and interface components to improve modularity, maintainability and testability.

## Project Structure

```text
HandDetection/
├── controllers/
│   ├── __init__.py
│   ├── fullscreen.py
│   ├── mouse.py
│   ├── scroll.py
│   ├── session.py
│   └── volume.py
├── core/
│   ├── __init__.py
│   ├── calibration.py
│   ├── gestures.py
│   ├── one_euro.py
│   └── tracking.py
├── ui/
├── tests/
├── HandTrackingModule.py
├── HandTracking_FullScreen.py
├── HandTracking_MouseControl.py
├── HandTracking_Scroll.py
├── HandTracking_VolumeControl.py
├── config.py
└── main.py
```

### Where to Make Changes

| Location | Responsibility |
| --- | --- |
| `config.py` | Gesture thresholds, camera settings, timing and sensitivity |
| `main.py` | Startup, shared webcam loop, keyboard commands and resource cleanup |
| `core/tracking.py` | MediaPipe detection and landmark extraction |
| `core/gestures.py` | Hand selection, pose confidence and mode switching |
| `core/calibration.py` | Guided calibration and persistent user profiles |
| `core/one_euro.py` | Velocity-adaptive cursor filtering |
| `controllers/session.py` | Dispatch frames to controllers and handle tracking loss |
| `controllers/{mouse,scroll,volume,fullscreen}.py` | Individual gestures and macOS actions |
| `ui/` | Webcam preview, calibration prompts and volume dial |
| `tests/` | Gesture algorithms and simulated camera sessions |

## Technologies

| Technology | Purpose |
| --- | --- |
| Python | Application logic and architecture |
| OpenCV | Video capture and visual feedback |
| MediaPipe | Hand landmark detection and tracking |
| AutoPy | Mouse and cursor interaction |
| NumPy | Numerical computation |
| CoreGraphics | Native macOS scroll events |
| AppleScript | System volume and fullscreen integration |
| ThreadPoolExecutor | Asynchronous system operations |
| JSON | Persistent calibration profiles |

## Installation

The desktop control functionality currently targets macOS.

### Clone the Repository

```bash
git clone https://github.com/thomazrass/HandDetection.git
cd HandDetection
```

### Create a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install Dependencies

```bash
pip install opencv-python mediapipe autopy numpy
```

Use a Python environment and MediaPipe version compatible with the project's legacy `mp.solutions.hands` API.

### macOS Permissions

Depending on the controls being used, the application may require the following permissions in **System Settings > Privacy & Security**:

- **Camera** — Access to the webcam.
- **Accessibility** — Mouse, scrolling and keyboard interactions.
- **Automation** — AppleScript-based system interactions.

## Usage

Run the application with all gesture controls enabled:

```bash
python3 main.py
```

To run an individual control mode:

```bash
python3 main.py --mode mouse
python3 main.py --mode scroll
python3 main.py --mode volume
python3 main.py --mode fullscreen
python3 main.py --mode tracking
```

The original `HandTracking*.py` files remain available as standalone launchers.

### Keyboard Shortcuts

| Key | Action |
| --- | --- |
| `Q` | Quit the application |
| `C` | Start calibration in combined, mouse or volume mode |
| `S` | Skip the calibration guide |

### Calibration

Press **C** in the webcam preview to initiate calibration.

The calibration process measures:

1. Closed thumb-index pinch distance.
2. Comfortable open pinch distance.
3. Upper-left movement boundary.
4. Lower-right movement boundary.

Press **S** during calibration to skip the guide.

The saved profile stays in `.hand-calibration.json` at the project root and is loaded automatically in supported modes.

## Future Improvements
- Configurable gesture-to-action mappings
- Application-specific gesture profiles
- Three-dimensional hand orientation and rotation-invariant gesture recognition
- More gestures such as pinch-to-zoom and desktop navigation
- Multi-monitor support
- Input latency, cursor stability and gesture recognition benchmarking
- Application packaging
- Cross-platform operating system support
