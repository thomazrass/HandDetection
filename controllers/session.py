"""Coordinate gesture controllers and their state across webcam frames."""
import math

import config
from controllers import fullscreen, scroll
from controllers.volume import Volume, palm_angle
from core.gestures import ModeFilter, choose_mode, confident_fingers, ok_sign
from ui.wheel import draw_wheel


class Session:
    def __init__(self, only, now):
        self.only = only
        self.mouse = None
        if only in (None, "mouse"):
            from controllers.mouse import Mouse
            self.mouse = Mouse()
        self.send_scroll = scroll.make_scroll() if only in (None, "scroll") else None
        self.volume = Volume() if only in (None, "volume") else None
        self.reset(now)

    def reset(self, now):
        if self.mouse:
            self.mouse.reset()
        if self.volume:
            self.volume.reset()
        self.modes = ModeFilter()
        self.spread = fullscreen.Spread()
        self.inertia = scroll.InertialScroll()
        self.last_reliable = now
        self.paused = False

    def close(self):
        if self.mouse:
            self.mouse.reset()
        if self.volume:
            self.volume.close()

    def resolve_mode(self, detected, count, reliable, now):
        # Clear held buttons on a sustained dropout, including late recovery.
        expired = now - self.last_reliable >= config.TRACKING_GRACE
        if self.paused and expired:
            if self.mouse:
                self.mouse.reset()
            if self.volume:
                self.volume.reset()
            if self.modes.candidate is None:
                self.modes.update("idle", 0)

        if not reliable:
            self.modes.candidate = None
            self.modes.frames = 0
            mode = self.modes.update("idle", 0) if expired else None
        else:
            mode = self.only or self.modes.update(detected, count)
            if mode is not None:
                self.last_reliable = now

        self.paused = mode is None
        if self.mouse:
            if self.paused:
                self.mouse.pause()
            elif mode != "mouse":
                self.mouse.reset()
        if self.volume and mode != "volume":
            self.volume.reset()
        if mode != "fullscreen":
            self.spread.update(None, now)
        return mode

    def update(self, frame, detector, count, points, fingers, now):
        height, width = frame.shape[:2]
        if self.only == "tracking":
            if points:
                print(points[4])
            return "Tracking"
        if self.only == "fullscreen":
            return fullscreen.handle_spread(detector, frame, self.spread)
        if self.only == "scroll":
            y = scroll.scroll_position(points, height)
            pixels = self.inertia.update(y, now)
            status = "Point two fingers up or down" if y is None else "Scrolling"
            return self.emit_scroll(pixels, status)

        # Check before volume because an OK sign can also look like an open palm.
        if self.only is None and count == 1 and ok_sign(points, self.modes.active == "wheel"):
            self.inertia.reset()
            mode = self.resolve_mode("wheel", count, True, now)
            if mode == "wheel":
                draw_wheel(frame, points)
                return "Wheel"
            return "OK"

        angle = palm_angle(points, active=self.volume.active) if self.volume and count == 1 else None
        y = scroll.scroll_position(points, height) if self.send_scroll and angle is None else None
        right_pose = bool(angle is None and self.mouse and count == 1
                          and self.mouse.detectionMode and self.mouse.right_pose(points, fingers))
        detected = "mouse" if right_pose else self.only or choose_mode(count, fingers, y, angle)

        reliable = count == 2
        if count == 1:
            # The middle finger can bend naturally during a right click.
            tips = (16, 20) if right_pose else (12, 16, 20)
            reliable = detected in ("scroll", "volume") or confident_fingers(points, tips)
            if reliable and detected == "mouse":
                reliable = math.dist(points[0][1:], points[9][1:]) >= config.MOUSE_MIN_PALM

        mode = self.resolve_mode(detected, count, reliable, now)
        if mode is None:
            status = self.modes.active.capitalize() if reliable else "Tracking paused"
        elif mode == "fullscreen":
            status = fullscreen.handle_spread(detector, frame, self.spread)
        elif mode == "volume":
            self.volume.update(frame, angle, points)
            status = "Volume"
        elif mode == "mouse":
            status = "Mouse " + self.mouse.update(points, fingers, width, height)
        else:
            status = mode.capitalize()

        if self.send_scroll:
            clicking = self.mouse.dragging or self.mouse.pressFrames > 0 or right_pose
            pixels = self.inertia.route(mode, detected, y, now, clicking)
            return self.emit_scroll(pixels, status)
        return status

    def emit_scroll(self, pixels, status):
        if pixels:
            self.send_scroll(pixels)
            if self.inertia.glide_until is not None:
                return "Gliding"
        return status
