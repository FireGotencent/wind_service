#!/usr/bin/env python3
import base64

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Body
from sqlalchemy.orm import Session
from typing import List, Optional

from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response
from app.services.upload_service import process_folder_upload, file_service, UploadedFile
from app.services.image_service import image_service
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.models.docker_models import DockerImage
from app.models.task_models import Task

router = APIRouter()

@router.post("/load-tar", response_model=DockerImage, status_code=status.HTTP_201_CREATED)
async def load_tar(
    tags: list[str],
    file: UploadedFile = Depends(EnsureExist(UploadedFile, column="id", alias="file_id")),
    db: Session = Depends(get_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    result = ResultE.do(
        docker_image
        for docker_image in image_service.load_tar(db, file.file_path, tags, BUCKET)
    )
    return result_into_response(result)

@router.post("/load-image", response_model=DockerImage, status_code=status.HTTP_201_CREATED)
async def load_image_from_local(
    tag:      Optional[str] = Body(...),
    image_id: Optional[str] = Body(...),
    db:       Session       = Depends(get_db),
):
    if tag is None and image_id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="tag and image_id are None"
        )
    result = image_service.load_tar_from_local(db ,str(tag or image_id))
    return result_into_response(result)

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
    return result_into_response(result)
