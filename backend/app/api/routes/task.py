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
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE, future_safe
from app.services.upload_service import file_service, archive_file_mapping, open_multi_archive_fs, FileVolumeMapping, async_multi_context
from app.services.task_service import task_service, container_output, assert_runbale_task
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse

router = APIRouter()

@router.patch("/task/config")
async def update_task_config(
    config_update: TaskConfigUpdate,
    task_run_id: str =  Body(...),
    db: AsyncSession = Depends(get_async_db),
    task: Task = Depends(EnsureExist(Task, alias="task_run_id", column="id")),
):
    """
    Update task configuration including volume mappings, device mappings,
    port mappings, and resource limits.
    """
    # Update volume mappings if provided
    if config_update.volume_mappings is not None:
        task.volume_mappings = config_update.volume_mappings

    # Update port mappings if provided
    if config_update.port_mappings is not None:
        task.port_mappings = config_update.port_mappings

    # Update device mappings if provided
    if config_update.device_mappings is not None:
        task.device_mappings = config_update.device_mappings

    # Update environment variables if provided
    if config_update.environment_variables is not None:
        task.environment_variables = config_update.environment_variables

    # Update resource limits if provided
    if config_update.mem_limit is not None:
        task.mem_limit = config_update.mem_limit

    if config_update.cpu_shares is not None:
        task.cpu_shares = config_update.cpu_shares

    if config_update.gpu_enabled is not None:
        task.gpu_enabled = config_update.gpu_enabled

    # Update command if provided
    if config_update.command is not None:
        task.command = config_update.command

    # Update description if provided
    if config_update.description is not None:
        task.description = config_update.description

    logger.info(f"{config_update.command = }")
    if config_update.command is not None:
        task.command = config_update.command

    # Save updated task
    return await future_result_into_response(task_service.update(db, db_obj=task, obj_in=task))


# 1. 创建任务
# @router.post("/", response_model=DockerImage, status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_task(
    name: str,
    command: list[str] = [],
    description: str = "",
    db: AsyncSession = Depends(get_async_db),
    image_id: str = Body(...),
    image: DockerImage = Depends(EnsureExist(DockerImage, column="id", alias="image_id")),
    # resource_config_id: str = Depends(EnsureExist(DockerImage, alias='image_id')),
):
    exists = (await task_service.exists_by_column(db, 'name', name))._inner_value
    if is_successful(exists):
        raise HTTPException(status_code=409, detail=f"task named: {name} already exists.")

    match exists.failure():
        case NotExistence():
            return await future_result_into_response(FutureResultE.from_typecast(
                task_service.create(
                    db,
                    Task(
                        image_id=image.id,
                        name=name,
                        resource_config_id="",
                        description=description,
                        command=command,
                        container_id=None,
                        started_at=None,
                        stopped_at=None,
                    )
                )
            ))
        case err:
            raise HTTPException(status_code=500, detail=f"{err}")


# 6. 启动任务
@router.post("/start/")
async def start_task(
    business_params: dict = {},
    task_run_id:    str = Body(...),
    method_type:    str = "白盒",
    algorithm_type: str = "PGD",
    task_type:      str = "对抗样本生成",
    task_name:      str = "PGD对抗样本生成",
    parent_task_id: str = "f54d72a78c264f9bb93695f522881e7c",
    user_name:      str = "zhangxueyou",
    task: Task = Depends(EnsureExist(Task, alias="task_run_id", column="id", filter=assert_runbale_task)),
    BUCKET: MinioBucket = Depends(get_minio),
    data_volumes: list[FileVolumeMapping] = Depends(archive_file_mapping),
):
    async def stream():
        async with async_multi_context([
            async_get_db_with_lock(task_service, task.id),
            open_multi_archive_fs(
                minio_bucket=BUCKET,
                archive_infos=data_volumes,
            )
        ]) as db_task_files:
            db_task, files     = db_task_files
            db,      lock_task = db_task
            if not is_successful(res :=
                await FutureResultE.do(
                    sse_stream
                    async for handlers   in FutureResultE.from_result(files)
                    async for real_task  in FutureResultE.from_result(lock_task)
                    async for sse_stream in task_service.start_task_sse(
                        db,
                        BUCKET,
                        real_task,
                        volume_mappings=[
                            {
                                "local_path": handlers.get(mapping.file.file_name),
                                "container_path": mapping.container_path,
                                "mode": mapping.mode,
                            }
                            for mapping in data_volumes
                        ],
                    )
                ).awaitable()
            ):
                yield SseMessage(
                    data=SseResponse(
                    resp_code=500,
                    resp_msg="响应错误",
                    data=SseData(
                            task_run_id=task.id,
                            task_name=task.name,
                            task_type="once",
                            user_name="user",
                            detail=str(res.failure()),
                        )
                    )
                ).model_dump_json()
                return
            async for sse_data in res.unwrap()._inner_value:
                yield sse_data
    return EventSourceResponse(
        stream(),
        headers={"Content-Type": "text/event-stream"}
    )

@router.get("", response_model=list[Task])
async def get_tasks(
    skip: int = 0,
    limit: int = 10,
    db: AsyncSession = Depends(get_async_db)
):
    """
    获取所有已上传的文件夹信息
    """
    result = task_service.get_page(db, skip=skip, limit=limit)
    # logger.info(f"{result = }")
    return await future_result_into_response(result)


# 6. 启动任务
@router.post("/stop/")
async def stop_task(
    task_run_id:    str = Body(...),
    user_name:      str = "zhangxueyou",
    timeout:        int = 3,
    task: Task = Depends(EnsureExist(Task, alias="task_run_id", column="id")),
    db: AsyncSession = Depends(get_async_db)
):
    logger.info(f"in stop {task_run_id}")
    return await future_result_into_response(task_service.stop_task(db, task, timeout))

# # 5. 删除任务
# @router.delete("/{task_id}/", response_model=dict)
# async def delete_task(task_id: int = Path(...)):
#     task = tasks_db.pop(task_id, None)
#     if not task:
#         raise HTTPException(status_code=404, detail="Task not found")
#     return {"message": f"Task with ID {task_id} has been deleted successfully."}

@router.post("/status")
async def get_task_status(
    task_id: str = Body(...),
    task: Task = Depends(EnsureExist(Task, alias="task_id", column="id")),
    db: AsyncSession = Depends(get_async_db),
):
    """
    查询任务状态和端口信息
    """
    return {
        "task_id": task.id,
        "task_name": task.name,
        "status": await future_result_into_response(task_service.update_container_status(db, task)),
        "container_id": task.container_id,
        "port_mappings": [
            {
                "host_port": pm["host_port"],
                "container_port": pm["container_port"],
                "protocol": pm["protocol"]
            } for pm in task.port_mappings
        ],
        "started_at": task.started_at.isoformat() if task.started_at else None,
        "stopped_at": task.stopped_at.isoformat() if task.stopped_at else None,
        "description": task.description,
        "command": task.command
    }

@router.post("/history_config")
async def get_task_history(
    task_id: str = Body(...),
    task: Task = Depends(EnsureExist(Task, alias="task_id", column="id")),
    db: AsyncSession = Depends(get_async_db),
):
    return await future_result_into_response(task_service.history_container_meta(task))

@router.post("/history_log")
async def get_task_history_log(
    task_id: str = Body(...),
    task: Task = Depends(EnsureExist(Task, alias="task_id", column="id")),
    db: AsyncSession = Depends(get_async_db),
):
    return await future_result_into_response(task_service.history_container_log(task))
