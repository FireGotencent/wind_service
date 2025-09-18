# app/models/file_upload.py
import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, LargeBinary
from sqlmodel import Field
from . import SQLModel
from typing import Optional
from app.utils import get_uuid4


class UploadedZip(SQLModel, table=True):
    __tablename__ = "uploaded_zips"

    id: str = Field(primary_key=True, default_factory=get_uuid4)
    file_path: str = Field(index=True, nullable=False)
    file_size: int = Field(nullable=False)
    uploaded_at: datetime.datetime = Field(default_factory=datetime.datetime.now, nullable=False)
    file_hash:   Optional[str] = Field(default=None, index=True)
    # uploader_id: Optional[int] = Field(default=None, foreign_key="user.id")
