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
from app.services.upload_service import file_service, archive_file_mapping, open_multi_archive_fs, FileVolumeMapping, async_multi_context, AvaiableFile
from app.services.modelfile_service import ModelFile, modelfile_service
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.models.modelfile_models import ModelFramework, SourceType, ModelStatus, SenarioType, ModelFileFormat, ModelType, ModelFileComplete
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile, UploadedFileType


router = APIRouter()


@router.post("/upload")
async def upload(
    file:          UploadFile,
    user:          str             = Body('default'),
    name:          str             = Body(..., description="模型名称"),
    description:   Optional[str]   = Body(default=None, description="图像分类模型"),
    model_type:    ModelType       = Body(description="模型名称"),
    framework:     ModelFramework  = Body(description="模型使用场景"),
    source_type:   SourceType      = Body(description="来源类型"),
    scenario_type: SenarioType     = Body(description="模型使用场景"),
    format:        ModelFileFormat = Body(...),
    version:       str             = Body("0.0.0", examples=["0.0.0"]),
    tags:          list[str]       = Body(...),
    db:            AsyncSession    = Depends(get_async_db),
    BUCKET:        MinioBucket     = Depends(get_minio),
    _:             None            = Depends(EnsureExist(ModelFile, column="name", alias="name", ensure_nonexist=True)),
):
    """
    **URL:** `http://127.0.0.1:19001/api-ai-server/target-model/upload`
    **方法:** `POST`
    **Content-Type:** `multipart/form-data`

    #### 请求参数
    | 参数名 | 类型 | 必填 | 描述 | 示例 |
    |--------|------|------|------|------|
    | name | string | 是 | 模型名称 | "VGG-16" |
    | description | string | 否 | 模型描述 | "图像分类模型" |
    | user | string | 是 | 用户名称 | "default" |
    | model_type | string | 是 | 模型类型: decision/generative | "decision" |
    | scenario_type | string | 是 | 应用场景: face/content/vehicle/drone/autonomous | "face_recognition" |
    | framework | string | 否 | 框架: tensorflow/pytorch/other | "tensorflow" |
    | format | string | 否 | 文件格式: h5/pb/onnx/safetensors/pt/zip | "h5" |
    | version | string | 否 | 版本号 | "1.0.0" |
    | tags | string | 否 | 标签，逗号分隔 | "classification,deeplearning,cnn" |
    | file | file | 是 | 模型文件，支持多种格式 | - |

    """
    return await future_result_into_response(
        FutureResultE.do(
            {
                "file": await db.refresh(uploaded) or uploaded,
                "model": modelfile,
            }
            async for uploaded in file_service.upload_file_stream(
                db,
                BUCKET,
                file,
                UploadedFileType.MODELFILE,
                UploadedFileType.MODELFILE.get_bucket_name(),
                settings.get_minio_user_upload_model_name(user, name, file.filename),
            )
            async for modelfile in FutureResultE.from_typecast(
                modelfile_service.create(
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
                        tags=tags,
                        model_file_id=uploaded.id,
                    )
                )
            )
        )
    )


@router.get("/{modelfile_id}")
async def get_modelfile(
    modelfile_id: str = Path(...),
    db: AsyncSession = Depends(get_async_db),
):
    """
    **URL:** `http://127.0.0.1:19001/api-ai-server/target-model/{model_id}`
    **方法:** `GET`
    **路径参数:** `modelfile_id` (模型ID)
    """
    return await future_result_into_response(
        FutureResultE.do(
            ModelFileComplete(
                file=modelfile.uploaded_file,
                model=modelfile
            )
            async for modelfile in FutureResultE.from_typecast(modelfile_service.get(db, modelfile_id, ["uploaded_file"]))
        )
    )

@router.get("/page/list")
async def get_page_list(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_db),
):
    """
    **URL:** `http://127.0.0.1:19001/api-ai-server/target-model/{model_id}`
    **方法:** `GET`
    **路径参数:** `modelfile_id` (模型ID)
    """
    return await future_result_into_response(
        FutureResultE.do(
            [
                ModelFileComplete(
                    file=model.uploaded_file,
                    model=model
                )
                for model in models
            ]
            async for models in FutureResultE.from_typecast(modelfile_service.get_page(db, skip=skip, limit=limit, include_relations=["uploaded_file"]))
        )
    )
