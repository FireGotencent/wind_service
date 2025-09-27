# app/api/endpoints/folder_upload.py
import base64

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.models.upload_models import UploadedFile
from app.api.deps import get_db, MinioBucket, get_minio
from app.core.config import settings
from app.core.type_alias import result_into_response, ResultE
from app.services.upload_service import process_folder_upload, AvaiableFile
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload

from returns.pipeline import is_successful

router = APIRouter()

@router.post("/upload-folder", response_model=UploadedFolderResponse, status_code=status.HTTP_201_CREATED)
async def upload_folder(
    file: UploadFile,
    db: Session = Depends(get_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="no filename"
        )
    if len(file.filename) >= 128:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exceed the maximum length of file name!"
        )

    result = ResultE.do(
        file_info
        for file in AvaiableFile.construct(file)
        for file_info  in
                process_folder_upload(file, db, BUCKET)
    ).alt(lambda err: HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"上传处理失败: {err}"
    ))
    return result_into_response(result)

@router.get("/uploaded-folders", response_model=List[UploadedFolderResponse])
async def get_uploaded_folders(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    获取所有已上传的文件夹信息
    """
    folders = db.query(UploadedFile).offset(skip).limit(limit).all()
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
    folder = db.query(UploadedFile).filter(UploadedFile.id == zip_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(db.query(UploadedFile).all())
        )
    data_res = BUCKET.get(settings.MINIO["data_source_bucket"], folder.file_path)
    if not is_successful(data_res):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(data_res.failure())
        )
    return UploadedFolderDownload(
        **folder.model_dump(),
        binary=base64.b64encode(data_res.unwrap()).decode("utf-8")
    )
