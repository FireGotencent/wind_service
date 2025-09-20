import datetime

from typing import List
from sqlmodel import Field, SQLModel, Column, JSON
from . import TableBase

class DockerImage(TableBase, table=True):
    image_id: str = Field(primary_key=False, nullable=False)
    tags: list[str] = Field(default=[], sa_column=Column(JSON))

class Attack(TableBase, table=True):
    image_id: str = Field(nullable=False, primary_key=False)
    command: list[str] = Field(default=[], sa_column=Column(JSON))
