# app/api/endpoints/folder_upload.py
import base64

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.models.upload_models import UploadedZip
from app.api.deps import get_db, MinioBucket, get_minio
from app.core.config import settings
from app.services.upload_service import process_folder_upload, is_zip_file
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload

from returns.pipeline import is_successful

router = APIRouter()

@router.post("/upload-folder", response_model=UploadedFolderResponse, status_code=status.HTTP_201_CREATED)
async def upload_folder(
    file: UploadFile = File(..., description="ZIP格式的文件夹压缩包"),
    db: Session = Depends(get_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    """
    上传ZIP格式的文件夹压缩包，解压并将内容存储到数据库
    """
    if len(file.filename) >= 128:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exceed the maximum length of file name!"
        )

    # 检查文件类型
    if not (content := is_zip_file(file)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="只支持ZIP格式的文件"
        )
    # 处理上传
    result = process_folder_upload(file, content, db, BUCKET)\
    .alt(lambda err: HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"上传处理失败: {err}"
    ))
    if not is_successful(result):
        raise result.failure()
    return result.unwrap()

@router.get("/uploaded-folders", response_model=List[UploadedFolderResponse])
async def get_uploaded_folders(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    获取所有已上传的文件夹信息
    """
    folders = db.query(UploadedZip).offset(skip).limit(limit).all()
    return folders

@router.get("/uploaded-folders/{folder_id}", response_model=UploadedFolderDownload)
async def get_uploaded_folder(
    zip_id: str,
    db: Session = Depends(get_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    """
    获取特定文件夹的详细信息及其包含的文件
    """
    folder = db.query(UploadedZip).filter(UploadedZip.id == zip_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )
    return UploadedFolderDownload(
        **folder.dict(),
        binary=base64.b64encode(BUCKET.get(settings.MINIO["data_source_bucket"], folder.file_path)).decode("utf-8")
    )
