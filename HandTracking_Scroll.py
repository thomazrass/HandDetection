"""Standalone launcher. Implementation lives in controllers/scroll.py."""
from controllers.scroll import InertialScroll, make_scroll, scroll_position

if __name__ == "__main__":
    from main import run
    run("scroll")
