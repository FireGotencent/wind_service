import datetime

from typing import Any, Optional
from sqlmodel import Field, Column, JSON
from pydantic import field_serializer, ConfigDict, BaseModel
from app.models.task_models import Task


class SseResponseMeta(BaseModel):
    model_config = ConfigDict(extra='allow')

    resp_code: int
    resp_msg:   str               = Field(default="操作成功",                    nullable=False)
    time_stamp: datetime.datetime = Field(default_factory=datetime.datetime.now, nullable=False)

    @field_serializer('time_stamp')
    def serialize_dt(self, dt: datetime.datetime, _):
        return dt.isoformat()


class SseData(BaseModel):
    model_config = ConfigDict(extra='allow')

    # parent_task_id: Optional[str] = Field(default=None, nullable=True)
    event:          Optional[str] = Field(default=None, nullable=True)
    method_type:    Optional[str] = Field(default=None, nullable=True)
    algorithm_type: Optional[str] = Field(default=None, nullable=True)
    task_run_id:    Optional[str] = Field(default=None, nullable=True)
    task_type:      Optional[str] = Field(default=None, nullable=True)
    task_name:      Optional[str] = Field(default=None, nullable=True)
    # user_name:      Optional[str] = Field(default=None, nullable=True)
    progress:       Optional[int] = Field(default=None, ge=0, le=100)
    message:        Optional[str] = Field(default=None, nullable=True)
    log:            Optional[str] = Field(default=None, nullable=True)
    details: dict[str, Any] = Field(default={}, nullable=True)


class SseResponse(SseResponseMeta):
    model_config = ConfigDict(extra='allow')

    data: SseData

class SseMessage(BaseModel):
    model_config = ConfigDict(extra='allow')

    data: SseResponse


def error_sse(
    error_msg: str,
    task: Task,
    code=500
) -> SseMessage:
    return SseMessage(
        data=SseResponse(
            resp_code=code,
            resp_msg="操作失败",
            data=SseData(
                event="initialize",
                task_run_id=task.id,
                task_name=task.name,
                task_type="once",
                user_name="user",
                progress=0,
                log="",
                details={
                    "error": f"{error_msg}"
                },
                method_type="None",
                algorithm_type="None",
                message="None",
            )
        )
    )
