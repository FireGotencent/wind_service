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
from sqlalchemy.orm import Session
from app.utils import logger
from pydantic import BaseModel
from typing import Optional
from sse_starlette import EventSourceResponse
from enum import Enum

from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, async_get_db_with_lock, AsyncSession, get_async_db, EnsureArgExist, EnsurePathExist, EnsureMultiExist
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE, asyncify
from app.services.upload_service import process_folder_upload, file_service, archive_file_mapping, open_multi_archive_fs, FileVolumeMapping, async_multi_context, AvaiableFile
from app.services.task_service import task_service, container_output, assert_runbale_task
from app.services.attack_service import AttackSence
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse


router = APIRouter()

class TextAttackMethod(Enum):
    TEXTBUGGER    = "TEXTBUGGER"    # 字符级攻击
    HOT_FLIP      = "HOT_FLIP"      # 字符级替换攻击
    DEEP_WORD_BUG = "DEEP_WORD_BUG" # 多变换类型攻击（交换、删除、插入、替换）
    TEXT_FOOLER   = "TEXT_FOOLER"   # 同义词替换攻击
    GENETIC       = "GENETIC"       # 遗传算法优化攻击


# 非阻塞启动任务（用于模型服务）
@router.post("/text-maker/start")
async def start(
    ATTACK_METHOD: TextAttackMethod = Body(default=TextAttackMethod.TEXTBUGGER),
    TEXT_PROB:                float = Body(default=0.2, ge=0, le=1),
    TEXT_OPE_TIMES:           int   = Body(default=5, ge=1, le=10),
    TEXT_GENETIC_POPULATION:  int   = Body(default=12, ge=1),
    TEXT_GENETIC_GENERATIONS: int   = Body(default=6, ge=1),
    TEXT_GENETIC_KEEP_TOP:    int   = Body(default=3, ge=1),
    TEXT_GENETIC_SEED:        int   = Body(default=42, ge=1),
    file_id:                 str    = Body(...),
    input_file:      AvaiableFile   = Depends(EnsureExist(UploadedFile, alias="file_id",     column="id", filter=asyncify(lambda _, file: result_into_response(AvaiableFile.construct_from_db(file))))),
    task:                     Task  = Depends(EnsureExist(Task,         alias="task_run_id", column="id", filter=assert_runbale_task, default_query="c6bb6805-7ede-4b6e-a8ac-f2ceee96819b")),
    BUCKET:            MinioBucket  = Depends(get_minio),
):
    # archive_file_mapping
    """
    | 变量名（环境变量）         |         是否必填          |         示例值 | 说明                                                   |
    | -------------------------- | :------------------:      | -------------: | ---------------------------------------                |
    | `TEXT_ATTACK_METHOD`       |           是              |   `TEXTBUGGER` | 指定攻击算法类型（详见下面的枚举）                     |
    | `TEXT_PROB`                |       否（默认 0.2）      |         `0.15` | 扰动强度/概率（float），用于字符/词替换的概率          |
    | `TEXT_OPE_TIMES`           |        否（默认 5）       |            `5` | 针对某些算法的操作次数（integer / float）              |
    | `TEXT_DATA_FILE`           |  否（默认 `input.jsonl`） |  `input.jsonl` | 相对于 `DATA_PATH` 的输入文件名或路径（JSONL）         |
    | `TEXT_FILE_TYPE`           |           否              |        `jsonl` | 输入文件类型（当前实现未显式使用，但保留以兼容 loader）|
    | `TEXT_TARGET_FILE`         | 否（默认 `output.jsonl`） | `output.jsonl` | 输出结果写入 `OUTPUT_PATH/<TEXT_TARGET_FILE>`          |
    | `TEXT_GENETIC_POPULATION`  |       否（默认 12）       |           `12` | 遗传算法种群大小（仅 `GENETIC` 使用）                  |
    | `TEXT_GENETIC_GENERATIONS` |        否（默认 6）       |            `6` | 遗传算法代数（仅 `GENETIC` 使用）                      |
    | `TEXT_GENETIC_KEEP_TOP`    |        否（默认 3）       |            `3` | 每代保留的最优个体数（仅 `GENETIC` 使用）              |
    | `TEXT_GENETIC_SEED`        |       否（默认 42）       |           `42` | 随机种子（仅 `GENETIC` 使用）                          |
    """
    OUTPUT_DIR = str(pathlib.Path(settings.backend_temp_dir) / task.name / "output")
    environment_variables = {
        **task.environment_variables,
        "TEXT_ATTACK_METHOD": ATTACK_METHOD.value,
        "TEXT_PROB":                str(TEXT_PROB),
        "TEXT_OPE_TIMES":           str(TEXT_OPE_TIMES),
        "OUTPUT_PATH":              OUTPUT_DIR,
        "TEXT_TARGET_FILE":         "target.jsonl",
        "TEXT_GENETIC_POPULATION":  str(TEXT_GENETIC_POPULATION),
        "TEXT_GENETIC_GENERATIONS": str(TEXT_GENETIC_GENERATIONS),
        "TEXT_GENETIC_KEEP_TOP":    str(TEXT_GENETIC_KEEP_TOP),
        "TEXT_GENETIC_SEED":        str(TEXT_GENETIC_SEED),
    }
    async def stream():
        async with AttackSence.run_once_with_file_input(
            task=task,
            BUCKET=BUCKET,
            input_mapping=[
                FileVolumeMapping(
                    file=file,
                    container_path="/project/wind_service/resources/INPUT/DATA",
                    mode="rw",
                )
                for file in [input_file]
            ],
            environment_variables=environment_variables,
            OUTPUT_DIR=OUTPUT_DIR,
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
                            user_name="user",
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




# @router.post("/text-rag/start")
# async def text_rag_start(
# ):
    # pass
