from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.application.services.run_service import RunService
from app.core.config import cors_origins, image_output_dir
from app.workflow.graph import build_graph


def create_app(
    output_dir: Path | None = None, *, search_delay: float = 1.5, image_delay: float = 4.0
) -> FastAPI:
    directory = output_dir or image_output_dir()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        graph = build_graph(directory, search_delay=search_delay, image_delay=image_delay)
        service = RunService(graph, directory)
        application.state.run_service = service
        try:
            yield
        finally:
            await service.close()

    application = FastAPI(title="Streamchat Backend", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    application.include_router(router)
    return application


app = create_app()
