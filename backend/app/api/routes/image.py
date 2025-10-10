#!/usr/bin/env python3
import base64
import json
import tarfile

from pathlib import Path
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Body
from fastapi.responses import StreamingResponse, JSONResponse
from typing import Optional

from app.utils import logger
from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, AsyncSession, get_async_db, Session
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, future_result_into_response, FutureResultE
from app.services.upload_service import process_folder_upload, file_service, UploadedFile, AvaiableFile, file_service, TarFile, uploadfile_as_temp_handle, async_tempfile, open_archive_fs
from app.services.image_service import image_service
from app.services.task_service import generator_to_async
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.models.docker_models import DockerImage
from app.models.task_models import Task

router = APIRouter()

@router.post("/load-tar", response_model=DockerImage, status_code=status.HTTP_201_CREATED)
async def load_tar(
    tags: list[str],
    file_id: str = Body(...),
    file: UploadedFile = Depends(EnsureExist(UploadedFile, column="id", alias="file_id")),
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio)
):
    return await future_result_into_response(image_service.load_tar(db, file.file_path, tags, BUCKET))

@router.post("/load-image", response_model=DockerImage, status_code=status.HTTP_201_CREATED)
async def load_image_from_local(
    tag:      Optional[str] = Body(...),
    image_id: Optional[str] = Body(...),
    db: AsyncSession = Depends(get_async_db),
):
    if tag is None and image_id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="tag and image_id are None"
        )
    return await future_result_into_response(image_service.load_tar_from_local(db ,str(tag or image_id)))

@router.get("/images", response_model=list[DockerImage])
async def get_images(
    skip: int = 0,
    limit: int = 10,
    db: AsyncSession = Depends(get_async_db),
):
    """
    获取所有已上传的文件夹信息
    """
    return await future_result_into_response(image_service.get_multi(db, skip=skip, limit=limit))

@router.post("/fs/list", status_code=status.HTTP_200_OK)
async def list_image_fs(
    image_id: str,
    path: str,
    flush: bool = False,
    db: AsyncSession = Depends(get_async_db),
):
    try:
        logger.info(f"in list_image_fs")
        async with image_service.open_image_as_container(db, image_id, flush=flush) as container:
            return [
                json.loads(string)
                # '/' in string
                for string in container.exec_run(
                    [
                        "find",
                        path,
                        "-maxdepth",
                        "1",
                        "-exec",
                        "stat",
                        """--format={ "file": "%n", "size": %s, "permissions": "%A", "owner": "%U", "group": "%G", "access_time": "%x", "modify_time": "%y", "change_time": "%z" }""",
                        "{}",
                        ";"
                    ]
                ).output.decode().strip("\n ").split("\n")
            ]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/fs/put_tar", status_code=status.HTTP_200_OK)
async def put_tar_image_fs(
    image_id: str,
    path: str,
    file: TarFile = Depends(TarFile.from_upload_file),
    db: AsyncSession = Depends(get_async_db),
    flush: bool = True,
):
    try:
        async with image_service.open_image_as_container(
            db,
            image_id,
            flush=flush
        ) as container:
            result = await image_service.copy_to_container(container, path, file.upload_file.file)
            return {
                "status": result_into_response(result),
                "output": [
                    json.loads(string)
                    for string in container.exec_run(
                        [
                            "find",
                            path,
                            "-maxdepth",
                            "1",
                            "-exec",
                            "stat",
                            """--format={ "file": "%n", "size": %s, "permissions": "%A", "owner": "%U", "group": "%G", "access_time": "%x", "modify_time": "%y", "change_time": "%z" }""",
                            "{}",
                            ";"
                        ]
                    ).output.decode().strip("\n ").split("\n")
                ]
            }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/fs/put", status_code=status.HTTP_200_OK)
async def put_to_image_fs(
    image_id: str,
    path: str,
    file: UploadFile,
    db: AsyncSession = Depends(get_async_db),
    flush: bool = True,
):
    try:
        async with async_tempfile(as_handle=False) as tar_file_path:
            with tarfile.open(tar_file_path, 'w') as tar:
                with uploadfile_as_temp_handle(file) as f:
                    TarFile.add_file_to_tar(f, tar, file.filename)

            async with image_service.open_image_as_container(
                db,
                image_id,
                flush=flush
            ) as container:
                with open(tar_file_path, "rb+") as f:
                    return result_into_response(await image_service.copy_to_container(container, path, f))

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/fs/load", status_code=status.HTTP_200_OK)
async def load_to_image_fs(
    path: str,
    image_id: str = Body(...),
    file_id: str = Body(...),
    file: UploadedFile = Depends(EnsureExist(UploadedFile, column="id", alias="file_id")),
    image: DockerImage = Depends(EnsureExist(UploadedFile, column="id", alias="image_id")),
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio),
):
    return await future_result_into_response(
        FutureResultE.do(
            a
            async for tar in FutureResultE.from_result(TarFile.construct_from_db(file))
            async for a   in FutureResultE.from_typecast(image_service.put_tar(db, path, image, BUCKET, tar))
        )
    )

@router.post("/fs/get", status_code=status.HTTP_200_OK)
async def get_from_image_fs(
    path: str,
    image_id: str = Body(...),
    image: DockerImage = Depends(EnsureExist(DockerImage, column="id", alias="image_id")),
    db: AsyncSession = Depends(get_async_db),
):
    stream = await future_result_into_response(
        image_service.get_from_image(db, path, image)
    )
    return StreamingResponse(
        generator_to_async(stream),
        headers={
            "Content-Disposition": f"attachment; filename={Path(path).name if path.endswith('.tar') else (Path(path).name + '.tar')}"
        }
    )
