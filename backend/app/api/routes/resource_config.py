#!/usr/bin/env python3
import base64

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.models.docker_models import DockerImage
from app.models.task_models import Task, ResourceConfig
from app.api.deps import get_db, MinioBucket, get_minio
from app.core.config import settings
from app.core.type_alias import ResultE, unwrap_result
from app.services.upload_service import process_folder_upload, file_service
from app.services.image_service import image_service
from app.schemas.upload_models import UploadedFolderResponse, UploadedFolderDownload

router = APIRouter()

