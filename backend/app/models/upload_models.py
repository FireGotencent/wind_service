# app/models/file_upload.py
import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, LargeBinary, BigInteger
from sqlmodel import Field
from . import TableBase
from typing import Optional
from app.utils import get_uuid4


class UploadedFile(TableBase, table=True):
    __tablename__ = "uploaded_file"

    file_path: str = Field(unique=True, index=True, nullable=False)
    file_size: int = Field(sa_type=BigInteger, nullable=False)
    file_hash: Optional[str] = Field(default=None, index=True)
    # uploader_id: Optional[int] = Field(default=None, foreign_key="user.id")
