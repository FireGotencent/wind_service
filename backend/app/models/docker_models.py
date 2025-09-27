import datetime

from typing import Any
from sqlmodel import Field, SQLModel, Column, JSON
from . import TableBase

class DockerImage(TableBase, table=True):
    image_id: str = Field(unique=True, primary_key=False, nullable=False)
    tags: list[str] = Field(default=[], sa_column=Column(JSON))

class DockerContainer(TableBase):
    image_id: str = Field(nullable=False, primary_key=False)
