# app/api/endpoints/folder_upload.py
import base64

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.models.docker_models import DockerImage
from app.api.deps import get_db, MinioBucket, get_minio
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result
from app.services.upload_service import process_folder_upload, file_service
from app.services.image_service import image_service
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload

router = APIRouter()

@router.post("/load-tar", response_model=DockerImage, status_code=status.HTTP_201_CREATED)
async def load_tar(
    file_id: str,
    tags: list[str],
    db: Session = Depends(get_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    result = ResultE.do(
        docker_image
        for file in file_service.get(db, file_id)
        for docker_image in image_service.load_tar(db, file.file_path, tags, BUCKET)
    )
    return unwrap_result(result)

@router.get("/images", response_model=List[DockerImage])
async def get_images(
    skip: int = 0,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """
    获取所有已上传的文件夹信息
    """
    result = image_service.get_multi(db, skip=skip, limit=limit)
    return unwrap_result(result)
