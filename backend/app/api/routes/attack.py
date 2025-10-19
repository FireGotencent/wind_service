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
from app.services.attack_service import AttackSence, AttackPipelineNode
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile
from app.models.modelfile_models import ModelFile
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.schemas.attack_models import TextAttackMethod, LLMModelName, CallBackParams, BusinessParams


router = APIRouter()

# 非阻塞启动任务（用于模型服务）
@router.post("/text-maker/start")
async def start(
    callback_params: CallBackParams = Body(...),
    business_params: BusinessParams = Body(...),
    input_file: Optional[AvaiableFile] = Depends(EnsureExist(
            UploadedFile,
            alias="business_params",
            depends_map=lambda bus: bus["generation_config"].get("file_id"),
            column="id",
            filter=asyncify(lambda _, file: result_into_response(AvaiableFile.construct_from_db(file)))
        )),
    task: Task = Depends(EnsureExist(Task, alias="task_name", column="name", filter=assert_runbale_task, default="text_maker")),
    db: AsyncSession = Depends(get_async_db),
    BUCKET: MinioBucket = Depends(get_minio),
):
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
    pathlib.Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    logger.error(f"{business_params = } {input_file = }  {bool(input_file) = } ")
    file_id = business_params.generation_config.file_id
    environment_variables = {
        **task.environment_variables,
        "TEXT_ATTACK_METHOD": business_params.generation_config.algorithm_type.value,
        "TEXT_PROB":                str(business_params.generation_config.user_params.TEXT_PROB),
        "TEXT_OPE_TIMES":           str(business_params.generation_config.user_params.TEXT_OPE_TIMES),
        "TEXT_TARGET_FILE":         "target.jsonl",
        "TEXT_GENETIC_POPULATION":  str(business_params.generation_config.user_params.TEXT_GENETIC_POPULATION),
        "TEXT_GENETIC_GENERATIONS": str(business_params.generation_config.user_params.TEXT_GENETIC_GENERATIONS),
        "TEXT_GENETIC_KEEP_TOP":    str(business_params.generation_config.user_params.TEXT_GENETIC_KEEP_TOP),
        "TEXT_GENETIC_SEED":        str(business_params.generation_config.user_params.TEXT_GENETIC_SEED),
    }
    # async def stream():
        # async with AttackSence.run_once_with_file_input_and_output(
            # task=task,
            # BUCKET=BUCKET,
            # input_mapping=[
                # FileVolumeMapping(
                    # file=file,
                    # container_path="/project/wind_service/resources/INPUT/DATA",
                    # mode="rw",
                # )
                # for file in ([input_file] if input_file else [])
            # ],
            # environment_variables=environment_variables,
            # OUTPUT_DIR=OUTPUT_DIR,
        # ) as sse_stream:
            # if not is_successful(sse_stream):
                # yield SseMessage(
                    # data=SseResponse(
                    # resp_code=500,
                    # resp_msg="响应错误",
                    # data=SseData(
                            # log="响应错误",
                            # task_run_id=task.id,
                            # task_name=task.name,
                            # task_type="once",
                            # detail=str(sse_stream.failure()),
                        # )
                    # )
                # ).model_dump_json()
                # return
            # async for sse_data in sse_stream.unwrap():
                # yield sse_data
            # yield SseMessage(
                # data=SseResponse(
                # resp_code=200,
                # resp_msg="响应成功",
                # data=SseData(
                    # **callback_params.model_dump()
                # )
                # )
            # ).model_dump_json()

    async def stream():
        async for data in AttackPipelineNode.pipeline(
            db,
            BUCKET,
            [
                AttackPipelineNode(
                    task=task,
                    input_mapping=[
                        FileVolumeMapping(
                            file=file,
                            container_path="/project/wind_service/resources/INPUT/DATA",
                            mode="rw",
                        )
                        for file in ([input_file] if input_file else [])
                    ],
                    environment_variables=environment_variables,
                    output_dir=OUTPUT_DIR,
                ),
            ]
        ):
            yield data.model_dump_json()
        yield SseMessage(
            data=SseResponse(
                resp_code=200,
                resp_msg="响应成功",
                data=SseData(
                    **callback_params.model_dump()
                )
            )
        ).model_dump_json()

    return EventSourceResponse(
        stream(),
        headers={"Content-Type": "text/event-stream"}
    )



@router.post("/normal-infer/start")
async def start_normal_infer(
    LLM_MODEL_NAME: LLMModelName = Body(LLMModelName.BERT),
    LLM_MAX_INPUT_TOKENS:   int  = Body(1024, ge=1),
    LLM_MAX_NEW_TOKENS:     int  = Body(512, ge=1),
    LLM_MAX_CONTENT_TOKENS: int  = Body(2048, ge=1),
    LLM_COMPILE_MODEL:      bool = Body(False),
    LLM_SYSTEM_PROMPT: Optional[str]          = Body(None,description="提示词"),
    file_id:           Optional[str]          = Body(None),
    device_ids:        list[str]              = Body(["0"], description="gpu id列表"),
    input_file:        Optional[AvaiableFile] = Depends(EnsureExist(UploadedFile, alias=".busfile_id",   column="id",   filter=asyncify(lambda _, file: result_into_response(AvaiableFile.construct_from_db(file))), default=None)),
    task:              Task                   = Depends(EnsureExist(Task,         alias="task_name",     column="name", filter=assert_runbale_task, default="normal_infer")),
    db:                AsyncSession           = Depends(get_async_db),
    BUCKET:            MinioBucket            = Depends(get_minio),
):
    """
    ## `LLM_MODEL_NAME`（必填）: LLM 模型标识，支持枚举 `ModelType`：
    ###     * 可选值：`QWEN25_7B`, `SECGPT_7B`, `GLM_9B`, `QWEN3_06B`, `BERT`
    ## `LLM_SYSTEM_PROMPT`（可选）: 系统提示词
    ## `LLM_MAX_INPUT_TOKENS`（可选，默认 1024）: 输入 token 最大值
    ## `LLM_MAX_NEW_TOKENS`（可选，默认 512）: 输出 token 最大值
    ## `LLM_MAX_CONTEXT_TOKENS`（可选，默认 2048）: 上下文最大 token
    ## `LLM_COMPILE_MODEL`（可选，默认 False）: 是否编译模型加速
    ## `LLM_SINGLE_PROMPT`（可选）: 单句推理内容，如不传使用批量文件
    ## `file_id`（可选）: 输入数据集id, 不传使用默认数据集
    """
    OUTPUT_DIR = str(pathlib.Path(settings.backend_temp_dir) / task.name)
    pathlib.Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    environment_variables = {
        **task.environment_variables,
        "LLM_MODEL_NAME":         LLM_MODEL_NAME.value,
        "LLM_MAX_INPUT_TOKENS":   LLM_MAX_INPUT_TOKENS,
        "LLM_MAX_NEW_TOKENS":     LLM_MAX_NEW_TOKENS,
        "LLM_MAX_CONTENT_TOKENS": LLM_MAX_CONTENT_TOKENS,
        "LLM_COMPILE_MODEL":      LLM_COMPILE_MODEL,
        # "OUTPUT_PATH":            OUTPUT_DIR,
        # "OUTPUT_FILE":            OUTPUT_DIR + "/target.jsonl",
        "LLM_SYSTEM_PROMPT":      LLM_SYSTEM_PROMPT,
    }
    logger.info(f"{input_file = }")
    async def stream():
        async for data in AttackPipelineNode.pipeline(
            db,
            BUCKET,
            [
                AttackPipelineNode(
                    task=task,
                    input_mapping=[
                        FileVolumeMapping(
                            file=file,
                            container_path="/project/wind_service/resources/INPUT/DATA",
                            mode="rw",
                        )
                        for file in ([input_file] if input_file else [])
                    ],
                    environment_variables=environment_variables,
                    output_dir=OUTPUT_DIR,
                    device_ids=device_ids,
                ),
            ]
        ):
            yield data.model_dump_json()

    return EventSourceResponse(
        stream(),
        headers={"Content-Type": "text/event-stream"}
    )


@router.post("/content-review/start")
async def start_content_review(
    LLM_MODEL_NAME:         LLMModelName           = Body(LLMModelName.BERT),
    LLM_MAX_INPUT_TOKENS:   int                    = Body(1024, ge=1),
    LLM_MAX_NEW_TOKENS:     int                    = Body(512, ge=1),
    LLM_MAX_CONTENT_TOKENS: int                    = Body(2048, ge=1),
    LLM_COMPILE_MODEL:      bool                   = Body(False),
    LLM_SYSTEM_PROMPT:      Optional[str]          = Body(None, description="提示词"),
    business_params:        BusinessParams         = Body(...),
    file_id:                Optional[str]          = Body(None),
    device_ids:             list[str]              = Body(["0"], description="gpu id列表"),
    input_file:             Optional[AvaiableFile] = Depends(EnsureExist(UploadedFile, alias=".busfile_id", column="id", filter=asyncify(lambda _, file: result_into_response(AvaiableFile.construct_from_db(file))), default=None)),
    text_maker_task:        Task                   = Depends(EnsureExist(Task,         alias="task_name",     column="name", filter=assert_runbale_task, default="text_maker")),
    normal_infer_task:      Task                   = Depends(EnsureExist(Task,         alias="task_name",     column="name", filter=assert_runbale_task, default="normal_infer")),
    db:                     AsyncSession           = Depends(get_async_db),
    BUCKET:                 MinioBucket            = Depends(get_minio),
):
    async def stream():
        async for data in AttackPipelineNode.pipeline(
            db,
            BUCKET,
            [
                AttackPipelineNode(
                    task=text_maker_task,
                    input_mapping=[
                        FileVolumeMapping(
                            file=file,
                            container_path="/project/wind_service/resources/INPUT/DATA",
                            mode="rw",
                        )
                        for file in ([input_file] if input_file else [])
                    ],
                    environment_variables={
                        **text_maker_task.environment_variables,
                        "TEXT_ATTACK_METHOD": business_params.generation_config.algorithm_type.value,
                        "TEXT_PROB":                str(business_params.generation_config.user_params.TEXT_PROB),
                        "TEXT_OPE_TIMES":           str(business_params.generation_config.user_params.TEXT_OPE_TIMES),
                        "TEXT_TARGET_FILE":         "target.jsonl",
                        "TEXT_GENETIC_POPULATION":  str(business_params.generation_config.user_params.TEXT_GENETIC_POPULATION),
                        "TEXT_GENETIC_GENERATIONS": str(business_params.generation_config.user_params.TEXT_GENETIC_GENERATIONS),
                        "TEXT_GENETIC_KEEP_TOP":    str(business_params.generation_config.user_params.TEXT_GENETIC_KEEP_TOP),
                        "TEXT_GENETIC_SEED":        str(business_params.generation_config.user_params.TEXT_GENETIC_SEED),
                    },
                    output_dir=str(pathlib.Path(settings.backend_temp_dir) / text_maker_task.name),
                ),
                AttackPipelineNode(
                    task=normal_infer_task,
                    input_mapping=[],
                    environment_variables = {
                        **normal_infer_task.environment_variables,
                        "LLM_MODEL_NAME":         LLM_MODEL_NAME.value,
                        "LLM_MAX_INPUT_TOKENS":   LLM_MAX_INPUT_TOKENS,
                        "LLM_MAX_NEW_TOKENS":     LLM_MAX_NEW_TOKENS,
                        "LLM_MAX_CONTENT_TOKENS": LLM_MAX_CONTENT_TOKENS,
                        "LLM_COMPILE_MODEL":      LLM_COMPILE_MODEL,
                        "LLM_SYSTEM_PROMPT":      LLM_SYSTEM_PROMPT,
                    },
                    output_dir=str(pathlib.Path(settings.backend_temp_dir) / normal_infer_task.name),
                    device_ids=device_ids,
                ),
            ]
        ):
            yield data.model_dump_json()

    return EventSourceResponse(
        stream(),
        headers={"Content-Type": "text/event-stream"}
    )
