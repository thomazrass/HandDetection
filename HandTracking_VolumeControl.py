"""Standalone launcher. Implementation lives in controllers/volume.py."""
from controllers.volume import Rotation, Volume, palm_angle, sync_volume

if __name__ == "__main__":
    from main import run
    run("volume")
