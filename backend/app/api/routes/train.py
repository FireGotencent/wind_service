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
from sqlalchemy.orm import Session
from app.utils import logger
from pydantic import BaseModel
from typing import Optional
from sse_starlette import EventSourceResponse
from enum import Enum

from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, async_get_db_with_lock, AsyncSession, get_async_db, EnsureArgExist, EnsurePathExist, EnsureMultiExist
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE, asyncify
from app.services.upload_service import file_service, archive_file_mapping, open_multi_archive_fs, FileVolumeMapping, async_multi_context, AvaiableFile
from app.services.task_service import task_service, container_output, assert_runbale_task
from app.services.attack_service import AttackSence
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile
from app.models.modelfile_models import ModelFile
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.schemas.attack_models import TextAttackMethod, LLMModelName


router = APIRouter()

class BertTask(Enum):
    MULTI = "multi"
    BINARY = "BINARY"

# 非阻塞启动任务（用于模型服务）
@router.post("/normal-train/start")
async def start(
    berttask:    BertTask     = Body(default=BertTask.MULTI),
    bert_epochs: int          = Body(default=3, ge=1),
    device_ids:  list[str]    = Body(["0"], description="gpu id 列表"),
    file_id:     Optional[str]          = Body(None),
    input_file:  Optional[AvaiableFile] = Depends(EnsureExist(UploadedFile, alias="file_id",   column="id",   filter=asyncify(lambda _, file: result_into_response(AvaiableFile.construct_from_db(file))), default=None)),
    task:        Task         = Depends(EnsureExist(Task,         alias="task_name", column="name", filter=assert_runbale_task, default="normal_train")),
    BUCKET:      MinioBucket  = Depends(get_minio),
):
    # archive_file_mapping
    """
    ## * `BERT_TASK`：`multi` 或 `binary`（默认 `multi`）。
    - * `multi`：运行多标签情感分布训练，调用 `train(...)`（期望数据包含情感列）。
    - * `binary`：运行二分类训练，调用 `train_binary(...)`（期望数据包含 `label` 字段或 `text`）。
    ## * `BERT_EPOCHS`：训练 epoch 数（默认 3）。
    ## `file_id`（可选）: 输入数据集id, 不传使用默认数据集
    """
    OUTPUT_DIR = str(pathlib.Path(settings.backend_temp_dir) / task.name / "output")
    environment_variables = {
        **task.environment_variables,
        "LLM_MODEL_NAME": "BERT",
        "OUTPUT_PATH":      OUTPUT_DIR,
        "TEXT_TARGET_FILE": "target.jsonl",
        "BERT_TASK":        berttask,
        "BERT_EPOCHS":      bert_epochs,
    }
    async def stream():
        async with AttackSence.run_once_with_file_input_and_output(
            task=task,
            BUCKET=BUCKET,
            input_mapping=[
                FileVolumeMapping(
                    file=file,
                    container_path="/project/wind_service/resources/INPUT/DATA",
                    mode="rw",
                )
                for file in ([input_file] if file_id else [])
            ],
            environment_variables=environment_variables,
            OUTPUT_DIR=OUTPUT_DIR,
            device_ids=device_ids,
        ) as sse_stream:
            if not is_successful(sse_stream):
                yield SseMessage(
                    data=SseResponse(
                    resp_code=500,
                    resp_msg="响应错误",
                    data=SseData(
                            log="响应错误",
                            task_run_id=task.id,
                            task_name=task.name,
                            task_type="once",
                            detail=str(sse_stream.failure()),
                        )
                    )
                ).model_dump_json()
                return
            async for sse_data in sse_stream.unwrap():
                yield sse_data
    return EventSourceResponse(
        stream(),
        headers={"Content-Type": "text/event-stream"}
    )

