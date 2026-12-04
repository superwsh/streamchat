from os import getenv
from pathlib import Path


def image_output_dir() -> Path:
    configured_path = getenv("STREAMCHAT_IMAGE_DIR")
    if configured_path:
        return Path(configured_path)
    return Path(__file__).resolve().parents[2] / "storage" / "generated"
