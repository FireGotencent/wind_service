#!/usr/bin/env python3
from enum     import Enum
from typing   import Optional
from datetime import datetime
from sqlmodel import Field,    SQLModel, Column, JSON
from pydantic import field_validator
from .        import TableBase

class TaskStatus(str, Enum):
   PENDING   = "pending"
   RUNNING   = "running"
   COMPLETED = "exited"
   FAILED    = "failed"
   Created   = "created"

class FileVolumeMapping(SQLModel):
    file_id: str
    container_path: str
    mode:           str = "rw"

class VolumeMapping(SQLModel):
    local_path: str
    container_path: str
    mode:           str = "rw"


class PortMapping(SQLModel):
    host_port:      int = Field(..., ge=1024, le=65535)
    container_port: int = Field(..., ge=1024, le=65535)
    protocol:       str = "tcp"

    @field_validator("protocol")
    @classmethod
    def validate_protocol(cls, value: str) -> str:
        """验证协议是否为允许的值"""
        allowed_protocols = {"tcp", "udp"}
        if value.lower() not in allowed_protocols:
            raise ValueError(f"协议必须是 {allowed_protocols} 中的一个")
        return value.lower()

class DeviceMapping(SQLModel):
    host_device:      str
    container_device: str
    permissions:      str = "rwm"

class TaskConfigUpdate(SQLModel):
    # Volume mappings
    volume_mappings: Optional[list[VolumeMapping]] = None
    # Port mappings
    port_mappings: Optional[list[PortMapping]] = None
    # Device mappings
    device_mappings: Optional[list[DeviceMapping]] = None
    # Environment variables
    environment_variables: Optional[dict[str, str]] = None
    # Resource limits
    mem_limit: Optional[str] = None
    cpu_shares: Optional[int] = None
    gpu_enabled: Optional[bool] = None
    # Command
    command: Optional[list[str]] = None
    # Description
    description: Optional[str] = None


# 合并 Task 和 Container 的表
class Task(TableBase, table=True):
    __tablename__ = 'task'

    image_id:           str                = Field(unique=False, index=True, nullable=False)
    name:               str                = Field(unique=True, index=True, nullable=False)
    description:        str                = Field(nullable=False)
    task_status:        TaskStatus         = Field(default=TaskStatus.Created)
    command:            list[str]          = Field(default=[], sa_column=Column(JSON))
    started_at:         Optional[datetime] = Field(nullable=True)
    stopped_at:         Optional[datetime] = Field(nullable=True)
    container_id:       Optional[str]      = Field(nullable=True)

    # 新增映射字段
    volume_mappings:       list[VolumeMapping] = Field(default=[], sa_column=Column(JSON))
    port_mappings:         list[PortMapping]   = Field(default=[], sa_column=Column(JSON))
    device_mappings:       list[DeviceMapping] = Field(default=[], sa_column=Column(JSON))
    environment_variables: dict[str, str]      = Field(default={}, sa_column=Column(JSON))

    # 其他Docker运行参数
    mem_limit: Optional[str] = None
    cpu_shares: Optional[int] = None
    gpu_enabled: Optional[bool] = None

    def stopable(self):
        return self.task_status == TaskStatus.RUNNING

    @field_validator("port_mappings")
    @classmethod
    def validate_port_mappings(cls, value: list) -> list[PortMapping]:
        return [PortMapping(**item) for item in value]


    @field_validator("volume_mappings")
    @classmethod
    def validate_volume_mapping(cls, value: list) -> list[VolumeMapping]:
        return [VolumeMapping(**item) for item in value]

    @field_validator("device_mappings")
    @classmethod
    def validate_device_mappings(cls, value: list) -> list[DeviceMapping]:
        return [DeviceMapping(**item) for item in value]
