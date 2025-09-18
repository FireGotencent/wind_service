# app/schemas/file_upload.py
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List

class FileContentBase(BaseModel):
    file_path: str
    file_name: str
    file_size: int

class FileContentCreate(FileContentBase):
    folder_id: int
    content: Optional[bytes] = None
    stored_path: Optional[str] = None

class FileContentResponse(FileContentBase):
    id: int
    folder_id: int
    uploaded_at: datetime
    
    class Config:
        from_attributes = True

class UploadedFolderBase(BaseModel):
    folder_name: str
    original_filename: str

class UploadedFolderCreate(UploadedFolderBase):
    pass



class UploadedFolderResponse(BaseModel):
    id: str
    uploaded_at: datetime
    file_path: str
    file_size: int
    file_hash: str

    class Config:
        from_attributes = True

class UploadedFolderDownload(UploadedFolderResponse):
    binary: str
