# app/schemas/file_upload.py
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class FileContentBase(BaseModel):
    file_path: str
    file_name: str
    file_size: int

class ZipCreate(BaseModel):
    file_path: str
    file_size: int
    file_hash: Optional[str]

class UploadedFolderBase(BaseModel):
    folder_name: str
    original_filename: str

class UploadedFolderCreate(UploadedFolderBase):
    pass


class UploadedFolderResponse(BaseModel):
    id: str
    updated_at: datetime
    created_at: datetime
    file_path: str
    file_size: int
    file_hash: str

    class Config:
        from_attributes = True

class UploadedFolderDownload(UploadedFolderResponse):
    binary: str


