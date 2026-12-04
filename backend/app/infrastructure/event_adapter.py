from collections.abc import Iterator, Mapping
from typing import Any

from app.models.event import BusinessEvent
from app.models.run import GeneratedImage


def public_image(image: GeneratedImage) -> GeneratedImage:
    return {**image, "image_url": f"/api/images/{image['image_id']}.svg"}


def node_started(run_id: str, node: str) -> BusinessEvent | None:
    if node == "search":
        return BusinessEvent.create("search.started", run_id)
    if node == "generate_image":
        return BusinessEvent.create("image.started", run_id)
    if node == "final_response":
        return BusinessEvent.create("message.started", run_id)
    return None


def node_updated(run_id: str, node: str, update: Mapping[str, Any]) -> BusinessEvent | None:
    if node == "search":
        return BusinessEvent.create(
            "search.completed", run_id, search_results=update["search_results"]
        )
    if node == "prompt":
        return BusinessEvent.create(
            "prompt.generated",
            run_id,
            prompt=update["prompt"],
            explanation=update["prompt_explanation"],
        )
    if node == "generate_image" and "generated_image" in update:
        return BusinessEvent.create(
            "image.completed", run_id, **public_image(update["generated_image"])
        )
    return None


def message_events(run_id: str, text: str) -> Iterator[BusinessEvent]:
    # 提示词很长时也保持有限数量的事件。
    chunk_size = max(16, (len(text) + 31) // 32)
    for start in range(0, len(text), chunk_size):
        yield BusinessEvent.create("message.delta", run_id, delta=text[start : start + chunk_size])
    yield BusinessEvent.create("message.completed", run_id, text=text)
