"""Manage the macOS menu and transparent HUD. No camera images cross this pipe."""
import json
from pathlib import Path
import select
import subprocess
import config
from ui.app_icons import ROOTS


def build_helper():
    source = Path(__file__).with_name("Desktop.swift").resolve()
    cache = source.parent.parent / "__pycache__"
    cache.mkdir(exist_ok=True)
    binary = cache / "HandDesktop"
    
    # rebuild the helper if it is missing or older than the swift source
    if not binary.exists() or binary.stat().st_mtime_ns < source.stat().st_mtime_ns:
        # st_mtime_ns gives the last modification time in nanoseconds
        subprocess.run(["/usr/bin/swiftc", "-module-cache-path", cache / "swift", source, "-o", binary], check=True)
    return binary


class Desktop:

    # python sends overlay updates through stdin and reads menu commands from stdout
    def __init__(self, preview):
        self.last = None
        
        # keep a slot for each missing app so the other icons stay in order
        self.paths = []

        for name in config.WHEEL_APPS:
            found_path = ""

            for root in ROOTS:
                application = root / f"{name}.app"

                if application.is_dir():
                    found_path = str(application)
                    break

            self.paths.append(found_path)

        args = [build_helper()]
        # match the webcam checkmark to the initial preview setting
        if preview:
            args.append("--preview")
            
        self.process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
       
        # wait up to ten seconds for swift to set up the menu
        if self.command(10) != "ready":
            self.close()
            raise RuntimeError("Desktop menu failed to start")

    def command(self, timeout=0):
        stream = self.process.stdout
        
        # a zero timeout lets the camera loop check for commands without waiting
        if select.select([stream], [], [], timeout)[0]:
            # stop tracking if the helper closes its output pipe
            return stream.readline().decode().strip() or "quit"
        
        return None

    def display(self, state):
        
        # add icon paths to a copy of the wheel state
        if state is not None and "apps" in state:
            state = dict(state, paths=self.paths)
            
        # send only changes as one json value per line with null to hide the panel
        if state != self.last:
            self.process.stdin.write((json.dumps(state) + "\n").encode())
            self.last = state

    def close(self):
        # closing stdin ends the swift input loop so the helper can quit
        self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            # force the helper to stop if it is still running after two seconds
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()
