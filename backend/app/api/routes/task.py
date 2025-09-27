#!/usr/bin/env python3
import base64
import asyncio

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List
from app.utils import logger
from fastapi import FastAPI, Path, Query, HTTPException, Body
from pydantic import BaseModel
from typing import List, Optional
from sse_starlette import EventSourceResponse
import time


from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, get_db_with_lock
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful
from app.services.upload_service import process_folder_upload, file_service
from app.services.task_service import task_service, container_output
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus
from app.models.upload_models import UploadedFile
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload

router = APIRouter()

# 示例数据模型
class ResourceConfig(BaseModel):
    id: int
    name: str
    cpu_limit: float
    memory_limit: str

class TaskBase(BaseModel):
    name: str
    description: Optional[str] = None
    resource_config_id: Optional[int] = None

class TaskUpdate(BaseModel):
    description: Optional[str] = None
    resource_config_id: Optional[int] = None

class TaskResponse(TaskBase):
    id: int
    task_status: str
    docker_id: Optional[str] = None
    container_status: str
    created_at: str
    updated_at: str
    started_at: Optional[str] = None
    stopped_at: Optional[str] = None
    resource_config: ResourceConfig

# 模拟任务存储
tasks_db = {}
resource_configs_db = {
    1: {"id": 1, "name": "default", "cpu_limit": 1.0, "memory_limit": "512m"},
    2: {"id": 2, "name": "high-cpu", "cpu_limit": 2.0, "memory_limit": "1g"}
}

# 1. 创建任务
# @router.post("/", response_model=DockerImage, status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_task(
    name: str,
    command: list[str] = [],
    description: str = "",
    db: Session = Depends(get_db),
    image_id: str = Body(...),
    image: DockerImage = Depends(EnsureExist(DockerImage, column="id", alias="image_id")),
    # resource_config_id: str = Depends(EnsureExist(DockerImage, alias='image_id')),
):
    exists = task_service.exists_by_column(db, 'name', name)
    if not is_successful(exists):
        raise HTTPException(status_code=500, detail=f"{exists.failure()}")
    elif exists.unwrap():
        raise HTTPException(status_code=409, detail=f"task named: {name} already exists.")
    result = task_service.create(
        db,
        Task(
            image_id=image.id,
            name=name,
            resource_config_id="",
            description=description,
            command=command,
        )
    )
    return result_into_response(result)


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
):

    async def stream_data():
        with get_db_with_lock(task_service, task.id) as db_task:
            db, lock_task = db_task
            if not is_successful(lock_task):
                yield error_sse(str(lock_task.failure()), task).model_dump_json()
                return
            real_task: Task = lock_task.unwrap()
            if not real_task.runable():
                yield error_sse(f"task {task.name} is {task.task_status}, not allowed!", task).model_dump_json()
                return
            real_task.task_status = TaskStatus.PENDING
            if not is_successful(res := task_service.update_with_lock(db, db_obj=real_task, obj_in=real_task)):
                yield error_sse(str(res.failure()), task).model_dump_json()
                return
            # PENDING
            initial_task = task_service.start_task(db, real_task)
            if not is_successful(initial_task):
                yield error_sse(str(initial_task.failure()), real_task).model_dump_json()
                return

            # RUNNING
            real_task.task_status = TaskStatus.RUNNING
            if not is_successful(res := task_service.update_with_lock(db, db_obj=real_task, obj_in=real_task)):
                yield error_sse(str(res.failure()), task).model_dump_json()
                return
            container = initial_task.unwrap()
            for d in container_output(container):
                logger.info(f"hello")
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
            real_task.task_status = TaskStatus.COMPLETED
            if not is_successful(res := task_service.update_with_lock(db, db_obj=real_task, obj_in=real_task)):
                yield error_sse(str(res.failure()), task).model_dump_json()
                return

    return EventSourceResponse(stream_data(), headers={"Content-Type": "text/event-stream"})

# # 7. 停止任务
# @router.post("/{task_id}/stop/")
# async def stop_task(task_id: str = Path(...)):
#     with get_db_with_lock(task_service, task_id) as db_task:
#         db, lock_task = db_task
#         task: Task = result_into_response(lock_task)
#         if task.stopable():
#             task.task_status = TaskStatus.Created
#             result_into_response(task_service.update_with_lock(db, db_obj=task, obj_in=task))
#         return task



@router.get("/abc")
async def main():
    async def iterator():
        for i in range(110):
            await asyncio.sleep(1)
            time.sleep(1)
            yield str(i) + "\n\n"
    return StreamingResponse(iterator(), headers={"Content-Type": "text/event-stream"})

@router.get("", response_model=list[Task])
async def get_tasks(
    skip: int = 0,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """
    获取所有已上传的文件夹信息
    """
    result = task_service.get_multi(db, skip=skip, limit=limit)
    logger.info(f"{result = }")
    return result_into_response(result)



# 6. 启动任务
@router.post("/stop/")
async def start_task(
    task_run_id:    str = Body(...),
    user_name:      str = "zhangxueyou",
    timeout:        int = 3,
    task: Task = Depends(EnsureExist(Task, alias="task_run_id", column="id")),
):
    result = task_service.stop_task(task, timeout)
    return result_into_response(result)

# # 3. 获取单个任务
# @router.get("/{task_id}/", response_model=TaskResponse)
# async def get_task(task_id: int = Path(..., title="The ID of the task to retrieve")):
#     task = tasks_db.get(task_id)
#     if not task:
#         raise HTTPException(status_code=404, detail="Task not found")
#     return task
# 
# # 4. 更新任务
# @router.patch("/{task_id}/", response_model=TaskResponse)
# async def update_task(task_id: int = Path(...), task_update: TaskUpdate = Body(...)):
#     task = tasks_db.get(task_id)
#     if not task:
#         raise HTTPException(status_code=404, detail="Task not found")
#     # 更新任务字段
#     if task_update.description is not None:
#         task["description"] = task_update.description
#     if task_update.resource_config_id is not None:
#         resource_config = resource_configs_db.get(task_update.resource_config_id)
#         if not resource_config:
#             raise HTTPException(status_code=400, detail="Invalid resource config ID")
#         task["resource_config"] = resource_config
#     task["updated_at"] = "2023-10-01T12:10:00Z"  # 模拟更新时间
#     return task
# 
# # 5. 删除任务
# @router.delete("/{task_id}/", response_model=dict)
# async def delete_task(task_id: int = Path(...)):
#     task = tasks_db.pop(task_id, None)
#     if not task:
#         raise HTTPException(status_code=404, detail="Task not found")
#     return {"message": f"Task with ID {task_id} has been deleted successfully."}
