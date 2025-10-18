#!/usr/bin/env python3
import base64
import asyncio
import time
import docker
import httpx
import pathlib

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Request
from fastapi.responses import StreamingResponse, Response
from fastapi import FastAPI, Path, Query, HTTPException, Body, Depends
from fastapi.responses import RedirectResponse, JSONResponse
from app.utils import logger
from typing import Optional
from sse_starlette import EventSourceResponse
from enum import Enum

from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, async_get_db_with_lock, AsyncSession, get_async_db, EnsureArgExist, EnsurePathExist, EnsureMultiExist
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE, asyncify
from app.services.upload_service import process_folder_upload, file_service, archive_file_mapping, open_multi_archive_fs, FileVolumeMapping, async_multi_context, AvaiableFile
from app.services.modelfile_service import ModelFile, ModelFile, modelfile_service
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.models.modelfile_models import ModelFramework, SourceType, ModelStatus, SenarioType, ModelFileFormat
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile


router = APIRouter()


# 非阻塞启动任务（用于模型服务）
@router.post("/upload")
async def upload(
    file: UploadFile,
    name: str = Body(..., description="模型名称"),
    description: Optional[str] = Body(default=None, description="图像分类模型"),
    model_type: ModelFile = Body(description="模型名称"),
    framework: ModelFramework = Body(description="模型使用场景"),
    source_type: SourceType = Body(description="来源类型"),
    scenario_type: SenarioType = Body(description="模型使用场景"),
    format: ModelFileFormat = Body(...),
    version: str = Body("0.0.0", examples=["0.0.0"]),
    tags: list[str] = Body(...),
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio),
    _: ModelFile = Depends(EnsureExist(ModelFile, column="name", alias="name", ensure_nonexist=True)),
):
    return await future_result_into_response(
        FutureResultE.do(
            modelfile
            async for modelfile in modelfile_service.create(
                db,
                ModelFile(
                    name=name,
                    description=description,
                    type=model_type,
                    framework=framework,
                    source_type=source_type,
                    scenario_type=scenario_type,
                    format=format,
                    version=version,
                    tags=tags
                )
            )
        )
    )
