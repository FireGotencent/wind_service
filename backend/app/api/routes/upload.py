# app/api/endpoints/folder_upload.py
import base64
import tempfile
import asyncio
import aiofiles
import json
import pathlib

from contextlib import asynccontextmanager
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Request, Body, Path
from fastapi.responses import StreamingResponse, JSONResponse


from app.models.upload_models import UploadedFile, UploadedFileType
from app.api.deps import get_async_db, MinioBucket, get_minio, EnsurePathExist, AsyncSession
from app.core.config import settings
from app.core.minio  import TempMinioFile
from app.core.type_alias import result_into_response, ResultE, Success, Any, Optional
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE
from app.services.upload_service import AvaiableFile, file_service, open_archive_fs
from app.services.task_service import generator_to_async
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.utils import logger

from returns.pipeline import is_successful

router = APIRouter()

@router.post("/upload", response_model=UploadedFolderResponse, status_code=status.HTTP_201_CREATED)
async def upload_folder(
    file: UploadFile,
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio),
):
    """
    ## **URL:** `http://127.0.0.1:19001/api-ai-server/dataset/upload`
    ## **方法:** `POST`  
    ## **Content-Type:** `multipart/form-data`
    | 参数名 | 类型 | 必填 | 描述 | 示例 |
    |--------|------|------|------|------|
    | name | string | 是 | 数据集名称 | "LFW人脸数据集" |
    | description | string | 否 | 数据集描述 | "用于人脸识别的数据集" |
    | data_type | string | 是 | 数据类型: image/text/audio/table | "image" |
    | scenario | string | 是 | 应用场景: face/content/vehicle/drone/autonomous | "face_recognition" |
    | format | string | 否 | 文件格式: zip/tar/csv/json/txt | "zip" |
    | version | string | 否 | 版本号 | "1.0.0" |
    | tags | string | 否 | 标签，逗号分隔 | "face,recognition,benchmark" |
    | sample_count | int | 否 | 样本数量 | 13233 |
    | file | file | 是 | 数据集文件，支持多种格式 | - |

    ### 支持的文件格式
    - zip
    - tar
    """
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

    return await future_result_into_response(
        file_service.upload_file_stream(db, BUCKET, file, UploadedFileType.SIMPLE, settings.MINIO["data_source_bucket"], file.filename)
    )

@router.get("/list", response_model=list[UploadedFolderResponse])
async def get_uploaded_folders(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_db),
):
    """
    ## **URL:** `http://127.0.0.1:19001/api-ai-server/dataset/list`  
    ## **方法:** `GET`  
    ## **Content-Type:** `application/x-www-form-urlencoded`

    | 参数名 | 类型 | 必填 | 描述 | 示例 |
    |--------|------|------|------|------|
    | skip | int | 是 | 偏移 | 1 |
    | limit | int | 是 | 每页数量 | 10 |
    """
    return await future_result_into_response(file_service.get_page(db, skip=skip, limit=limit))


@router.get("/{file_id}/download")
async def get_uploaded_folder(
    file_id: str = Path(...),
    file: Optional[UploadedFile] = Depends(EnsurePathExist(
            UploadedFile,
            alias="file_id",
            column="id",
        )),
    BUCKET: MinioBucket = Depends(get_minio)
):
    """
    下载数据集
    """
    stream, file = unwrap_result(
        ResultE.do(
            (stream, file)
            for stream in BUCKET.get_bytes_stream(file.type.get_bucket_name(), file.file_path)
        )
    )
    return StreamingResponse(
        generator_to_async(stream),
        headers={
            "Content-Disposition": f"attachment; filename={pathlib.Path(file.file_path).name}"
        }
    )

@router.post("/{file_id}/preivew/download", status_code=status.HTTP_200_OK)
async def get_file(
    file_path: str,
    request:   Request,
    file_id:   str = Path(...),
    db:        AsyncSession = Depends(get_async_db),
    BUCKET:    MinioBucket  = Depends(get_minio)
):
    """
    从数据集{file_id}中下载文件{file_path}
    """
    try:
        async def stream_data(file: AvaiableFile):
            async with open_archive_fs(
                file,
                BUCKET,
                file.uploaded_file.type.get_bucket_name(),
                file.file_path,
            ) as dir:
                if not is_successful(dir):
                    logger.error(f"下载文件{file_path}失败: {str(dir.failure())}")
                    yield json.dumps({"status": "error", "msg": str(dir.failure())}, ensure_ascii=False)
                    return
                full_path = pathlib.Path(str(dir.unwrap()))  /  file_path
                if not full_path.exists():
                    logger.error(f"{file.file_name}中不存在{file_path}")
                    return
                async with aiofiles.open(full_path, mode="rb+") as handle:
                    while True:
                        chunk = await handle.read(8192)
                        yield chunk
                        if await request.is_disconnected():
                            break
                        if not chunk:
                            yield b''
                            break

        return await future_result_into_response(
            file_service.get_avaiable_file(db, file_id)
            .map(lambda file:
                StreamingResponse(
                    stream_data(file),
                    headers={
                        "Content-Disposition": f"attachment; filename={file_path}"
                    }
                )
            )
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"message": f"服务器内部错误: {str(e)}"}
        )

@router.get("/{file_id}/preview", status_code=status.HTTP_200_OK)
async def list_file_meta(
    file_id: str = Path(...),
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    """
    ## **URL:** `http://127.0.0.1:19001/api-ai-server/dataset/{dataset_id}/preview`
    ## **方法:** `GET`  
    ## **路径参数:** `dataset_id` (数据集ID)  
    """
    return await future_result_into_response(
        FutureResultE.do(
            f
            async for file in file_service.get_avaiable_file(db, file_id)
            async for f    in FutureResultE.from_typecast(file_service.list_meta(BUCKET, file))
        )
    )

@router.post("/{file_id}/preview/upload", status_code=status.HTTP_200_OK)
async def put_file(
    file:    UploadFile,
    file_id: str = Path(...),
    db:      AsyncSession = Depends(get_async_db),
    BUCKET:  MinioBucket  = Depends(get_minio),
):
    """
    向数据集{file_id}中上传文件
    """
    def update_hash(uploaded_file: UploadedFile):
        return file_service.update_meta(db, BUCKET, uploaded_file)

    return await future_result_into_response(
        FutureResultE.do(
            avaiablefile.uploaded_file
            async for avaiablefile in FutureResultE.from_typecast(
                file_service.get(db, file_id)
                .map(lambda res: res.bind(AvaiableFile.construct_from_db))
            )
            async for _ in FutureResultE.from_typecast(
                file_service.put_file_to_archive(
                    BUCKET,
                    avaiablefile,
                    file
                )(lambda _: update_hash( avaiablefile.uploaded_file))
            )
        )
    )
