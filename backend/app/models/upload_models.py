# app/models/file_upload.py
import datetime

from app.core.config import settings
from sqlalchemy import Column, Integer, String, DateTime, Text, LargeBinary, BigInteger
from sqlmodel import Field,    Column, JSON, Enum
from enum     import Enum as PyEnum
from . import TableBase
from typing import Optional
from app.utils import get_uuid4

class UploadedFileType(PyEnum):
    SIMPLE = "SIMPLE"
    MODELFILE = "MODELFILE"
    DATASET = "DATASET"

    def get_bucket_name(self) -> str:
        match self:
            case UploadedFileType.SIMPLE:
                return settings.MINIO["data_source_bucket"]
            case UploadedFileType.DATASET:
                return settings.MINIO["dataset_bucket"]
            case UploadedFileType.MODELFILE:
                return settings.MINIO["model_bucket"]

    def get_bucket_name(self) -> str:
        match self:
            case UploadedFileType.SIMPLE:
                return settings.MINIO["data_source_bucket"]
            case UploadedFileType.DATASET:
                return settings.MINIO["dataset_bucket"]
            case UploadedFileType.MODELFILE:
                return settings.MINIO["model_bucket"]


class UploadedFile(TableBase, table=True):
    __tablename__ = "uploaded_file"

    file_path: str = Field(index=True, nullable=False)
    file_size: int = Field(sa_type=BigInteger, nullable=False)
    file_hash: Optional[str] = Field(default=None, index=True)

    # 模型类型和框架
    type: UploadedFileType = Field(
        default=UploadedFileType.SIMPLE,
        sa_column=Column(Enum(UploadedFileType)),
        description="模型类型: 决策式/生成式"
    )
    # uploader_id: Optional[int] = Field(default=None, foreign_key="user.id")
