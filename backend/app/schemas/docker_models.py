# app/schemas/file_upload.py
from pydantic import BaseModel
from datetime import datetime
from app.core.type_alias import Optional

class DockerImageCreate(BaseModel):
    tag: str

class DockerImageUpdate(BaseModel):
    folder_id: int
    content: Optional[bytes] = None
    stored_path: Optional[str] = None

