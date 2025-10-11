#!/usr/bin/env python3
import base64
import asyncio
import time
import docker
import httpx

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.utils import logger
from fastapi import FastAPI, Path, Query, HTTPException, Body, Depends
from pydantic import BaseModel
from typing import Optional
from sse_starlette import EventSourceResponse
from fastapi.responses import RedirectResponse, JSONResponse


from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, async_get_db_with_lock, AsyncSession, get_async_db
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE
from app.services.upload_service import process_folder_upload, file_service
from app.services.task_service import task_service, container_output
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMappingUpdate, DeviceMapping, VolumeMapping
from app.models.upload_models import UploadedFile
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence

router = APIRouter()

class TaskConfigUpdate(BaseModel):
    # Volume mappings
    volume_mappings: Optional[list[VolumeMappingUpdate]] = None

    # Port mappings
    port_mappings: Optional[list[PortMapping]] = None

    # Device mappings
    device_mappings: Optional[list[DeviceMapping]] = None

    # Environment variables
    environment_variables: Optional[dict[str, str]] = None

    # Resource limits
    mem_limit: Optional[str] = None
    cpu_shares: Optional[int] = None
    gpu_enabled: Optional[bool] = None

    # Command
    command: Optional[list[str]] = None

    # Description
    description: Optional[str] = None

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
        task.volume_mappings = result_into_response(
            Fold.collect(
                await asyncio.gather(*[
                    FutureResultE.from_typecast(file_service.get(db, mapping.file_id)).awaitable()
                    for mapping in config_update.volume_mappings
                ]),
                IOResultE.from_value(())
            )
        )._inner_value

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
            return await future_result_into_response(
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
            )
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
    task: Task = Depends(EnsureExist(Task, alias="task_run_id", column="id")),
    BUCKET: MinioBucket = Depends(get_minio),
    volume_mappings: Optional[list[VolumeMapping]] = Body(..., examples=[]),
    device_ids: Optional[list[str]] = Body(..., examples=[]),
):

    async def stream_data():
        async with async_get_db_with_lock(task_service, task.id) as db_task:
            db, lock_task = db_task
            if not is_successful(lock_task):
                yield error_sse(str(lock_task.failure()), task).model_dump_json()
                return
            real_task: Task = lock_task.unwrap()
            if not real_task.runable():
                yield error_sse(f"task {task.name} is {task.task_status}, not allowed to run!", task).model_dump_json()
                return
            initial_task = await task_service.start_task(
                    db,
                    real_task,
                    device_ids=device_ids,
                    volume_mappings=volume_mappings
            ).awaitable()
            if not is_successful(initial_task._inner_value):
                yield error_sse(str(initial_task.failure()), real_task).model_dump_json()
                return

            container = initial_task._inner_value.unwrap()
            async for d in container_output(container):
                yield SseMessage(
                    data=SseResponse(
                        resp_code=200,
                        resp_msg="操作成功",
                        data=SseData(
                            **d,
                            task_run_id=task.id,
                            task_name=task.name,
                            task_type="once",
                            user_name="user",
                        )
                    )
                ).model_dump_json()
                await asyncio.sleep(0)
            # COMPLETED
            if not is_successful(res := (await task_service.set_task_status(db, real_task, TaskStatus.COMPLETED))._inner_value):
                yield error_sse(str(res.failure()), task).model_dump_json()
                return

    return EventSourceResponse(stream_data(), headers={"Content-Type": "text/event-stream"})

# 非阻塞启动任务（用于模型服务）
@router.post("/start-async/")
async def start_task_async(
    task_run_id: str = Body(...),
    volume_mappings: Optional[list[VolumeMapping]] = Body(..., examples=[]),
    device_ids: Optional[list[str]] = Body(..., example=[]),
    task: Task = Depends(EnsureExist(Task, alias="task_run_id", column="id")),
    db: AsyncSession = Depends(get_async_db),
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
        if not real_task.runable():
            raise HTTPException(
                status_code=400,
                detail=f"Task {task.name} is {task.task_status}, not allowed to run!"
            )

        # 启动任务但不等待完成
        container = await future_result_into_response(task_service.start_task(
            db,
            real_task,
            device_ids=device_ids,
            volume_mappings=volume_mappings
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

@router.get("", response_model=list[Task])
async def get_tasks(
    skip: int = 0,
    limit: int = 10,
    db: AsyncSession = Depends(get_async_db)
):
    """
    获取所有已上传的文件夹信息
    """
    result = task_service.get_multi(db, skip=skip, limit=limit)
    # logger.info(f"{result = }")
    return await future_result_into_response(result)


# 6. 启动任务
@router.post("/stop/")
async def stop_task(
    task_run_id:    str = Body(...),
    user_name:      str = "zhangxueyou",
    timeout:        int = 3,
    task: Task = Depends(EnsureExist(Task, alias="task_run_id", column="id")),
):
    logger.info(f"in stop {task_run_id}")
    result = task_service.stop_task(task, timeout)
    return result_into_response(result)

# # 5. 删除任务
# @router.delete("/{task_id}/", response_model=dict)
# async def delete_task(task_id: int = Path(...)):
#     task = tasks_db.pop(task_id, None)
#     if not task:
#         raise HTTPException(status_code=404, detail="Task not found")
#     return {"message": f"Task with ID {task_id} has been deleted successfully."}

# 模型推理代理API
@router.post("/predict")
async def predict_with_model(
    url: str = Query(..., description="url to redirect"),
    task_id: str = Query(..., description="task to connect"),
    db: AsyncSession = Depends(get_async_db),
):
    # 检查任务状态
    task: Task = await future_result_into_response(FutureResultE.from_typecast(task_service.get(db, task_id)))
    if task.task_status != TaskStatus.RUNNING:
        raise HTTPException(
            status_code=400,
            detail=f"Task {task.name} is not running (status: {task.task_status})"
        )

    # 获取第一个可用的端口（假设模型运行在第一个端口上）
    first_port_mapping = task.port_mappings[0]
    host_port = first_port_mapping["host_port"]

    # 构造目标容器的 URL
    target_url = f"http://192.168.1.98:{host_port}/{url}"
    # if request.query_params:
        # target_url += f"?{request.query_params}"

    logger.info(f"Redirecting to: {target_url}")

    # 返回重定向响应
    return RedirectResponse(url=target_url, status_code=307)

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
        "status": await future_result_into_response(task_service.get_container_status(db, task)) if task.task_status == TaskStatus.RUNNING else task.task_status.value,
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
