from os import getenv
from pathlib import Path


def image_output_dir() -> Path:
    configured_path = getenv("STREAMCHAT_IMAGE_DIR")
    if configured_path:
        return Path(configured_path)
    return Path(__file__).resolve().parents[2] / "storage" / "generated"


def cors_origins() -> list[str]:
    origins = getenv("STREAMCHAT_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [origin.strip() for origin in origins.split(",") if origin.strip()]
