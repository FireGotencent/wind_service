import base64
import asyncio
import time
import docker
import pathlib
import tempfile

from contextlib import asynccontextmanager
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Request
from fastapi import FastAPI, Path, Query, HTTPException, Body, Depends
from sqlalchemy.orm import Session
from app.utils import logger
from pydantic import BaseModel
from typing import Optional
from sse_starlette import EventSourceResponse
from enum import Enum

from app.api.deps import get_db, MinioBucket, get_minio, EnsureExist, async_get_db_with_lock, AsyncSession, get_async_db, EnsureArgExist, EnsurePathExist
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE, Success, Failure
from app.services.upload_service import file_service, archive_file_mapping, open_multi_archive_fs, FileVolumeMapping, async_multi_context, AvaiableFile, UploadedFile
from app.services.task_service import task_service, container_output, assert_runbale_task
from app.models.docker_models import DockerImage
from app.models.modelfile_models import ModelFile
from app.models.task_models import Task
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse


@asynccontextmanager
async def asyncify_contextmanager(context):
    with context as yield_ele:
        yield yield_ele
        for i in pathlib.Path(yield_ele).iterdir():
            logger.warning(f"销毁 {yield_ele} remove {i}")


class AttackPipelineNode:
    def __init__(
        self,
        task: Task,
        input_mapping: list[FileVolumeMapping],
        environment_variables: dict[str, str],
        output_dir: str,
        **kwargs
    ):
        self.task = task
        self.input_mapping = input_mapping
        self.environment_variables = environment_variables
        self.output_dir = output_dir
        self.options = kwargs

    async def run_node(self, db: AsyncSession, BUCKET: MinioBucket, node_output: list[FileVolumeMapping] = []):
        async with AttackSence.run_once_with_file_input_and_output(
            task=self.task,
            db=db,
            BUCKET=BUCKET,
            input_mapping=self.input_mapping + node_output,
            environment_variables=self.environment_variables,
            OUTPUT_DIR=self.output_dir,
            **self.options
        ) as result_sse_stream:
            if not is_successful(result_sse_stream):
                self.output = result_sse_stream
                yield result_sse_stream
                return
            async for sse_data in result_sse_stream.unwrap():
                logger.info(f"{sse_data = }")
                if sse_data.data.resp_code != 200:
                    yield Failure(sse_data.data.data.detail)
                else:
                    yield Success(sse_data)
            self.output = AvaiableFile.construct_from_db(sse_data.data.data.file)

    @staticmethod
    async def pipeline(db: AsyncSession, BUCKET: MinioBucket, nodes: list['AttackPipelineNode']):
        output_mapping = []
        for node in nodes:
            logger.warning(f"{output_mapping = }")
            async for sse_result_data in node.run_node(db, BUCKET, output_mapping):
                if not is_successful(sse_result_data):
                    yield error_sse(str(sse_result_data.failure()), node.task)
                    return
                yield sse_result_data.unwrap()
            if not is_successful(node.output):
                yield error_sse(str(node.output.failure()), node.task)
                return
            output_mapping = [
                FileVolumeMapping(
                    file=node.output.unwrap(),
                    container_path="/project/wind_service/resources/INPUT/DATA",
                )
            ]

class AttackSence:
    @staticmethod
    @asynccontextmanager
    async def run_once_with_file_input_and_output(
        task: Task,
        db: AsyncSession,
        BUCKET: MinioBucket,
        input_mapping: list[FileVolumeMapping],
        environment_variables: dict[str, str],
        OUTPUT_DIR: str,
        **kwargs,
    ):
        pathlib.Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
        async with async_multi_context([
            # async_get_db_with_lock(task_service, task.id),
            open_multi_archive_fs(
                minio_bucket=BUCKET,
                archive_infos=input_mapping,
            ),
            asyncify_contextmanager(tempfile.TemporaryDirectory(dir=OUTPUT_DIR)),
        ]) as files_outdir:
            files, output_dir = files_outdir
            yield (
                await FutureResultE.do(
                    sse_stream
                    async for handlers   in FutureResultE.from_result(files)
                    async for sse_stream in task_service.start_task_sse(
                        db,
                        BUCKET,
                        task,
                        volume_mappings=[
                            {
                                "local_path": pathlib.Path(handlers.get(mapping.file.file_name)).parent,
                                "container_path": mapping.container_path,
                                "mode": mapping.mode,
                            }
                            for mapping in input_mapping
                        ] + [
                            {
                                "local_path":     output_dir,
                                "container_path": output_dir,
                                "mode": "rw",
                            }
                        ],
                        output_path=output_dir,
                        environment_variables={**environment_variables, "OUTPUT_PATH": output_dir},
                        **kwargs
                    )
                ).awaitable()
            )._inner_value
