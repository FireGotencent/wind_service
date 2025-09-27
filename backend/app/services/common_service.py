from typing import TypeVar, Generic, List, Any
from sqlalchemy.orm import Session, InstrumentedAttribute
from fastapi import HTTPException, status, Depends
from returns.result import ResultE, Success, Failure, safe
from pydantic import BaseModel
from app.models import TableBase
from app.utils import logger


# 定义泛型类型，用于支持不同的模型
ModelType = TypeVar("ModelType", bound=TableBase)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)

class CommonService(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    通用服务类，支持增删改查操作。
    单例模式：确保全局只有一个实例。
    """
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(CommonService, cls).__new__(cls)
        return cls._instance

    def __init__(self, model: type[ModelType]):
        """
        初始化通用服务类。
        :param model: 数据库模型类
        """
        self.model = model

    def create(self, db: Session, obj_in: CreateSchemaType) -> ResultE[ModelType]:
        """
        创建新记录。
        :param db: 数据库会话
        :param obj_in: 创建数据的输入模式
        :return: 创建的数据库对象或错误信息
        """
        try:
            obj_data = obj_in.model_dump()
            db_obj = self.model(**obj_data)
            db.add(db_obj)
            db.commit()
            db.refresh(db_obj)
            return Success(db_obj)
        except Exception as e:
            db.rollback()
            return Failure(e)

    def get(self, db: Session, id: str) -> ResultE[ModelType]:
        """
        根据ID获取记录。
        :param db: 数据库会话
        :param id: 记录ID
        :return: 数据库对象或None（如果未找到）
        """
        try:
            obj = db.query(self.model).filter(self.model.id == id).first()
            if obj:
                return Success(obj)
            else:
                raise Exception(f"no {type(self.model)} has id {id}")
        except Exception as e:
            return Failure(Exception(f"failed to get by id: {e}"))

    def get_multi(
        self, db: Session, *, skip: int = 0, limit: int = 100
    ) -> ResultE[list[ModelType]]:
        """
        获取多条记录。
        :param db: 数据库会话
        :param skip: 跳过的记录数
        :param limit: 返回的最大记录数
        :return: 记录列表
        """
        try:
            objs = db.query(self.model).offset(skip).limit(limit).all()
            return Success(objs)
        except Exception as e:
            return Failure(Exception(f"failed to get_multi: {e}"))

    def update(
        self, db: Session, *, db_obj: ModelType, obj_in: UpdateSchemaType
    ) -> ResultE[ModelType]:
        """
        更新记录。
        :param db: 数据库会话
        :param db_obj: 需要更新的数据库对象
        :param obj_in: 更新数据的输入模式
        :return: 更新后的数据库对象或错误信息
        """
        try:
            obj_data = obj_in.model_dump(exclude_unset=True)
            for key, value in obj_data.items():
                setattr(db_obj, key, value)
            db.add(db_obj)
            db.commit()
            db.refresh(db_obj)
            return Success(db_obj)
        except Exception as e:
            db.rollback()
            return Failure(Exception(f"failed to update {type(self.model)} for : {e}"))

    def delete(self, db: Session, *, id: str) -> ResultE[bool]:
        """
        删除记录。
        :param db: 数据库会话
        :param id: 记录ID
        :return: 是否删除成功
        """
        try:
            obj = db.query(self.model).filter(self.model.id == id).first()
            if obj is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
            db.delete(obj)
            db.commit()
            return Success(True)
        except Exception as e:
            db.rollback()
            return Failure(Exception(f"failed to delete {type(self.model)} for : {e}"))

    def exists_by_column(
        self, db: Session, column_name: str, value: Any
    ) -> ResultE[ModelType]:
        """
        检查某一列是否存在指定值, 若存在返回该值。
        :param db: 数据库会话
        :param column_name: 列名
        :param value: 要检查的值
        :return: 是否存在匹配的记录（True/False）或错误信息
        """
        try:
            logger.info(f"{column_name = }{value = }")
            column = getattr(self.model, column_name, None)
            # 查询是否存在匹配的记录
            obj = db.query(self.model).filter(column == value).first()
            if obj:
                return Success(obj)
            return Failure(Exception(f"failed to check existence by column: not found!"))
        except Exception as e:
            return Failure(Exception(f"failed to check existence by column: {e}"))

    def get_with_lock(self, db: Session, id: str) -> ResultE[ModelType]:
        """
        根据ID获取记录。
        :param db: 数据库会话
        :param id: 记录ID
        :return: 数据库对象或None（如果未找到）
        """
        try:
            obj = db.query(self.model).filter(self.model.id == id).with_for_update(nowait=True).first()
            if obj:
                return Success(obj)
            else:
                raise Exception(f"no {type(self.model)} has id {id}")
        except Exception as e:
            return Failure(Exception(f"failed to get by id: {e}"))

    def update_with_lock(
        self, db: Session, *, db_obj: ModelType, obj_in: UpdateSchemaType
    ) -> ResultE[ModelType]:
        """
        带锁更新记录（不提交事务）。
        :param db: 数据库会话
        :param db_obj_id: 需要更新的数据库对象的 ID
        :param obj_in: 更新数据的输入模式
        :return: 更新后的数据库对象或错误信息
        """
        try:
            # 将输入数据应用到数据库对象
            obj_data: dict[str, Any] = obj_in.model_dump(exclude_unset=True)
            for key, value in obj_data.items():
                setattr(db_obj, key, value)

            # 添加到会话（但不提交）
            db.add(db_obj)
            db.flush()  # 刷新以确保更改被写入会话（但未提交到数据库）

            return Success(db_obj)
        except Exception as e:
            db.rollback()  # 发生异常时回滚事务
            return Failure(Exception(f"Failed to update {type(self.model)} for id {db_obj}: {e}"))
