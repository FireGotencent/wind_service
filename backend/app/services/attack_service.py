import base64
import asyncio
import time
import docker
import httpx
import pathlib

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
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE, Fold, unwrap_result, IOResultE
from app.services.upload_service import process_folder_upload, file_service, archive_file_mapping, open_multi_archive_fs, FileVolumeMapping, async_multi_context, AvaiableFile
from app.services.task_service import task_service, container_output, assert_runbale_task
from app.models.docker_models import DockerImage
from app.models.task_models import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping, TaskConfigUpdate
from app.models.upload_models import UploadedFile
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload
from app.schemas.error_models import NotExistence
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse



class AttackSence:
    def __init__(self):
        pass

    @staticmethod
    @asynccontextmanager
    async def run_once_with_file_input(
        task: Task,
        BUCKET: MinioBucket,
        input_mapping: list[FileVolumeMapping],
        environment_variables: dict[str, str],
        OUTPUT_DIR: str,
    ):
        async with async_multi_context([
            async_get_db_with_lock(task_service, task.id),
            open_multi_archive_fs(
                minio_bucket=BUCKET,
                archive_infos=input_mapping,
            ),
        ]) as db_task_files:
            db_task, files     = db_task_files
            db,      lock_task = db_task
            yield (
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
                                "local_path": pathlib.Path(handlers.get(mapping.file.file_name)).parent,
                                "container_path": mapping.container_path,
                                "mode": mapping.mode,
                            }
                            for mapping in input_mapping
                        ] + [
                            {
                                "local_path":     OUTPUT_DIR,
                                "container_path": OUTPUT_DIR,
                                "mode": "rw",
                            }
                        ],
                        output_path=OUTPUT_DIR,
                        environment_variables=environment_variables,
                    )
                ).awaitable()
            )._inner_value
