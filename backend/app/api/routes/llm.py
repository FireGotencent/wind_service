#!/usr/bin/env python3
import base64
import asyncio
import time
import docker
import httpx

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Request
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.orm import Session
from app.utils import logger
from fastapi import FastAPI, Path, Query, HTTPException, Body, Depends
from pydantic import BaseModel
from typing import Optional
from sse_starlette import EventSourceResponse
from fastapi.responses import RedirectResponse, JSONResponse

from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, async_get_db_with_lock, AsyncSession, get_async_db, EnsureArgExist, EnsurePathExist
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE
from app.services.upload_service import process_folder_upload, file_service
from app.services.task_service import task_service, container_output, assert_runbale_task
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence

router = APIRouter()

# 非阻塞启动任务（用于模型服务）
@router.post("/start")
async def start_task_async(
    task_run_id:     str                           = Body(...),
    volume_mappings: Optional[list[VolumeMapping]] = Body(default=None),
    device_ids:      Optional[list[str]]           = Body(default=None),
    device_count:    Optional[int]                 = Body(default=None,        ge=0),
    task:            Task                          = Depends(EnsureExist(Task, alias="task_run_id", column="id", filter=assert_runbale_task)),
    db:              AsyncSession                  = Depends(get_async_db),
):
    """
    非阻塞启动任务，用于模型服务
    返回任务状态和端口信息，任务在后台运行
    """
    async with async_get_db_with_lock(task_service, task.id) as db_task:
        db, lock_task = db_task
        if not is_successful(lock_task):
            raise HTTPException(status_code=500, detail=f"Failed to lock task: {lock_task.failure()}")

        real_task: Task = result_into_response(lock_task)
        # 启动任务但不等待完成
        container = await future_result_into_response(task_service.start_task(
            db,
            real_task,
            device_ids=device_ids,
            device_count=device_count,
            volume_mappings=volume_mappings,
        ))

        # 构建端口映射信息
        port_info = [
            {
                "host_port": pm["host_port"],
                "container_port": pm["container_port"],
                "protocol": pm["protocol"]
            } for pm in real_task.port_mappings
        ]

        return {
            "task_id":       real_task.id,
            "task_name":     real_task.name,
            "status":        real_task.task_status.value,
            "container_id":  str(container.id),
            "port_mappings": port_info,
            "message":       "模型启动成功，可以使用 /predict/ API 进行推理"
        }


# 模型推理代理API
@router.post("/predict/{task_id}/{remaining_path:path}")
async def predict_with_model(
    request: Request,
    remaining_path: str,
    task:    Task = Depends(EnsurePathExist(Task, alias="task_id", column="id")),
):
    if len(task.port_mappings) == 0:
        raise HTTPException(status_code=409, detail=f"task is not able to be rediect")
    if task.task_status != TaskStatus.RUNNING:
        raise HTTPException(
            status_code=400,
            detail=f"Task {task.name} is not running (status: {task.task_status})"
        )

    first_port_mapping = task.port_mappings[0]
    container_port = first_port_mapping["container_port"]
    target_url = f"http://{task.container_id}:{container_port}/{remaining_path}"
       # 提取请求体、头部信息和查询参数
    body = await request.body()
    headers = dict(request.headers)
    query_params = dict(request.query_params)

    logger.info(f"{target_url = }")
    # 创建异步 HTTP 客户端并转发请求
    async with httpx.AsyncClient() as client:
        try:
            # 转发 POST 请求到目标服务
            response = await client.post(
                url=target_url,
                content=body,
                headers=headers,
                params=query_params
            )
            # 返回目标服务的响应
            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=dict(response.headers)
            )
        except Exception as e:
            # 捕获异常并返回错误信息
            raise HTTPException(status_code=500, detail=f"Failed to forward request: {str(e)}")

