# app/api/endpoints/folder_upload.py
import base64
import tempfile

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from fastapi.responses import StreamingResponse
from typing import List

from app.models.upload_models import UploadedFile
from app.api.deps import get_async_db, MinioBucket, get_minio, AsyncSession
from app.core.config import settings
from app.core.minio  import TempMinioFile
from app.core.type_alias import result_into_response, ResultE
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE
from app.services.upload_service import process_folder_upload, AvaiableFile, file_service
from app.services.task_service import generator_to_async
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.utils import logger

from returns.pipeline import is_successful

router = APIRouter()

@router.post("/upload-folder", response_model=UploadedFolderResponse, status_code=status.HTTP_201_CREATED)
async def upload_folder(
    file: UploadFile,
    db: AsyncSession = Depends(get_async_db),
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

    result = FutureResultE.do(
        file_info
        async for file in FutureResultE.from_result(AvaiableFile.construct(file))
        async for file_info in
                process_folder_upload(file, db, BUCKET)
    )
    return await future_result_into_response(result)

@router.get("/uploaded-folders", response_model=List[UploadedFolderResponse])
async def get_uploaded_folders(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_db),
):
    """
    获取所有已上传的文件夹信息
    """
    return await future_result_into_response(file_service.get_multi(db, skip=skip, limit=limit))

@router.get("/uploaded-folders/{folder_id}")
async def get_uploaded_folder(
    file_id: str,
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    """
    获取特定文件夹的详细信息及其包含的文件
    """
    folder = (
            await file_service.get(db, file_id)
            .awaitable()
    )._inner_value.alt(lambda e:
        HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    )
    stream, file = unwrap_result(
        ResultE.do(
            (stream, file)
            for file   in folder
            for stream in BUCKET.get_bytes_stream(settings.MINIO["data_source_bucket"], file.file_path)
        )
    )
    return StreamingResponse(
        generator_to_async(stream),
        headers={
            "Content-Disposition": f"attachment; filename={file.file_path.split('/')[-1]}"
        }
    )

@router.post("/list", status_code=status.HTTP_200_OK)
async def list_file(
    file_id: str,
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    return await future_result_into_response(
        FutureResultE.do(
            f
            async for file in FutureResultE.from_typecast(
                file_service.get(db, file_id)
                .map(lambda res: res.bind(AvaiableFile.construct_from_db))
            )
            async for f    in FutureResultE.from_typecast(file_service.list_zip(BUCKET, file, tempfile.mkdtemp()))
        )
    )
