import datetime

from typing import Any, Optional, Type
from sqlmodel import Field, Column, JSON
from pydantic import field_serializer, ConfigDict, BaseModel
from app.models.task_models import Task

# 数据模型类，用于封装异常中携带的数据
class NotExistenceData(BaseModel):
    model: Type[Any]  # 指定模型类型
    filter_by: str    # 过滤条件

# 自定义异常类
class NotExistence(Exception):
    def __init__(self, data: NotExistenceData):
        self.data = data
        super().__init__(f"Record not found for model {data.model.__name__} with filter: {data.filter_by}")
