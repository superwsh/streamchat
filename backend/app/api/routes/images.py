from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.api.dependencies import RunServiceDep

router = APIRouter(prefix="/api/images", tags=["images"])


@router.get("/{image_id}.svg", response_class=FileResponse)
async def get_image(image_id: str, service: RunServiceDep) -> FileResponse:
    path = service.image_path(image_id)
    if path is None:
        raise HTTPException(404, detail="图片不存在")
    return FileResponse(path, media_type="image/svg+xml")
