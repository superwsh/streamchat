import json
from dataclasses import asdict

from app.models.event import BusinessEvent


def encode_sse(event: BusinessEvent) -> str:
    data = json.dumps(asdict(event), ensure_ascii=False, separators=(",", ":"))
    return f"id: {event.seq}\nevent: {event.event}\ndata: {data}\n\n"
