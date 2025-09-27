#!/usr/bin/env python3

from enum import Enum
from typing import List, Optional
from datetime import datetime
from sqlmodel import Field, SQLModel, Column, JSON
from . import TableBase

class TaskStatus(str, Enum):
   PENDING   = "pending"
   RUNNING   = "running"
   COMPLETED = "completed"
   FAILED    = "failed"
   Created   = "created"

# ResourceConfig 表：表示资源限制配置
class ResourceConfig(TableBase, table=True):
    __tablename__ = "resource_config"
    name:          str   = Field(unique=False, nullable=False)
    cpu_limit:     float = Field(default=1.0)
    memory_limit:  str   = Field(default="512m")
    disk_limit:    Optional[str] = None  # 磁盘限制，可选
    network_limit: Optional[str] = None  # 网络带宽限制，可选


# 合并 Task 和 Container 的表
class Task(TableBase, table=True):
    __tablename__ = 'task'

    image_id:           str                = Field(unique=False, index=True, nullable=False)
    name:               str                = Field(unique=True, index=True, nullable=False)
    resource_config_id: str                = Field(index=True, nullable=False)
    description:        str                = Field(nullable=False)
    task_status:        TaskStatus         = Field(default=TaskStatus.Created)
    command:            list[str]          = Field(default=[], sa_column=Column(JSON))
    started_at:         Optional[datetime] = Field(nullable=True)
    stopped_at:         Optional[datetime] = Field(nullable=True)
    container_id:       Optional[str]      = Field(nullable=True)

    def runable(self):
        return (self.task_status != TaskStatus.RUNNING or self.task_status != TaskStatus.PENDING)

    def stopable(self):
        return self.task_status == TaskStatus.RUNNING
