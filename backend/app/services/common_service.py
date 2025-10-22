from datetime import datetime
from typing import TypeVar, Generic, Sequence, Any, Sequence
from fastapi import HTTPException, status, Depends
from pydantic import BaseModel

from sqlalchemy import bindparam, func, or_, select, update  # noqa: F401
from sqlalchemy.ext.asyncio import AsyncSession as SQLAlchemyAsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import Session, AsyncSession
from app.core.type_alias import ResultE, Success, Failure, future, FutureResultE, Optional
from app.models import TableBase
from app.utils import logger
from app.schemas.error_models import NotExistence, NotExistenceData


# 定义泛型类型，用于支持不同的模型
ModelType = TypeVar("ModelType", bound=TableBase)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)

class CommonService(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    通用服务类，支持增删改查操作。
    """
    def __init__(self, model: type[ModelType]):
        """
        初始化通用服务类。
        :param model: 数据库模型类
        """
        self.model = model

    @future
    async def create(self, db: SQLAlchemyAsyncSession, obj_in: CreateSchemaType) -> ResultE[ModelType]:
        """
        创建新记录。
        :param db: 异步数据库会话
        :param obj_in: 创建数据的输入模式
        :return: 创建的数据库对象或错误信息
        """
        try:
            obj_data = obj_in.model_dump()
            db_obj = self.model(**obj_data)
            db.add(db_obj)
            await db.commit()
            await db.refresh(db_obj)
            return Success(db_obj)
        except Exception as e:
            await db.rollback()
            return Failure(e)

    @future
    async def get(self, db: SQLAlchemyAsyncSession, id: str,  include_relations: Optional[list[str]] = None) -> ResultE[ModelType]:
        """
        根据ID获取记录。
        :param db: 异步数据库会话
        :param id: 记录ID
        :return: 数据库对象或None（如果未找到）
        """
        try:
            query = select(self.model).filter(self.model.id == id)
            if include_relations:
                for relation in include_relations:
                    # 使用 selectinload 进行关联加载
                    query = query.options(selectinload(getattr(self.model, relation)))

            obj = (await db.execute(query)).scalar_one_or_none()
            if obj:
                return Success(obj)
            else:
                raise Exception(f"no {type(self.model)} has id {id}")
        except Exception as e:
            return Failure(Exception(f"failed to get by id: {e}"))

    @future
    async def get_multi(self, db: SQLAlchemyAsyncSession, ids: list[str], ignore_missing_obj: bool = True) -> ResultE[list[ModelType]]:
        """
        根据ID列表一次性获取多个记录，并按照输入ID的顺序返回。

        :param db: 异步数据库会话
        :param ids: 记录ID列表
        :return: 数据库对象列表或错误信息
        """
        try:
            if not ids:
                return Success([])

            result = await db.execute(
                select(self.model).filter(self.model.id.in_(ids))
            )
            objects = result.scalars().all()

            # 创建ID到对象的映射
            id_to_obj = {obj.id: obj for obj in objects}

            # 按照输入ID的顺序构建结果列表
            ordered_objects = []
            missing_ids = []

            for id in ids:
                if id in id_to_obj:
                    ordered_objects.append(id_to_obj[id])
                else:
                    missing_ids.append(id)

            logger.info(f"{ordered_objects = } {missing_ids = }")
            if (not ignore_missing_obj) and missing_ids:
                return Failure(Exception(f"未找到ID为 {missing_ids} 的记录"))

            return Success(ordered_objects)

        except Exception as e:
            return Failure(Exception(f"获取多个对象时发生错误: {e}"))

    @future
    async def get_page(
        self, db: SQLAlchemyAsyncSession, *, skip: int = 0, limit: int = 100,  include_relations: Optional[list[str]] = None
    ) -> ResultE[dict[str, Any]]:
        """
        获取多条记录，返回带分页信息的数据。
        :param db: 异步数据库会话
        :param skip: 跳过的记录数
        :param limit: 返回的最大记录数
        :param include_relations: 需要加载的关联关系列表
        :return: 包含分页信息的字典
        """
        try:
            # 获取总记录数
            count_query = select(func.count()).select_from(self.model)
            total_items = (await db.execute(count_query)).scalar()

            # 获取数据
            query = select(self.model).offset(skip).limit(limit)
            if include_relations:
                for relation in include_relations:
                    # 使用 selectinload 进行关联加载
                    query = query.options(selectinload(getattr(self.model, relation)))
            objs = (await db.execute(query)).scalars().all()

            # 计算分页信息
            current_page = (skip // limit) + 1 if limit > 0 else 1
            total_pages = (total_items + limit - 1) // limit if limit > 0 else 1
            start_index = skip + 1 if total_items > 0 else 0
            end_index = min(skip + limit, total_items)

            # 构建返回数据（只包含data字段）
            result = {
                "data": {
                    "items": objs,
                    "pagination": {
                        "current_page": current_page,
                        "total_pages": total_pages,
                        "page_size": limit,
                        "total_items": total_items,
                        "start_index": start_index,
                        "end_index": end_index
                    }
                }
            }

            return Success(result)
        except Exception as e:
            return Failure(Exception(f"failed to get_page: {e}"))

    @future
    async def update(
        self, db: SQLAlchemyAsyncSession, *, db_obj: ModelType, obj_in: UpdateSchemaType
    ) -> ResultE[ModelType]:
        """
        更新记录。
        :param db: 异步数据库会话
        :param db_obj: 需要更新的数据库对象
        :param obj_in: 更新数据的输入模式
        :return: 更新后的数据库对象或错误信息
        """
        try:
            obj_data = obj_in.model_dump(exclude_unset=True)
            for key, value in obj_data.items():
                setattr(db_obj, key, value)
            db_obj.updated_at = datetime.now()
            db.add(db_obj)
            await db.commit()
            await db.refresh(db_obj)
            return Success(db_obj)
        except Exception as e:
            await db.rollback()
            return Failure(Exception(f"failed to update {type(self.model)} for : {e}"))

    @future
    async def delete(self, db: SQLAlchemyAsyncSession, *, id: str) -> ResultE[bool]:
        """
        删除记录。
        :param db: 异步数据库会话
        :param id: 记录ID
        :return: 是否删除成功
        """
        try:
            result = await db.execute(
                select(self.model).filter(self.model.id == id)
            )
            obj = result.scalar_one_or_none()
            if obj is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
            await db.delete(obj)
            await db.commit()
            return Success(True)
        except Exception as e:
            await db.rollback()
            return Failure(Exception(f"failed to delete {type(self.model)} for : {e}"))

    @future
    async def exists_by_column(
        self, db: SQLAlchemyAsyncSession, column_name: str, value: Any
    ) -> ResultE[ModelType]:
        """
        检查某一列是否存在指定值, 若存在返回该值。
        :param db: 异步数据库会话
        :param column_name: 列名
        :param value: 要检查的值
        :return: 是否存在匹配的记录（True/False）或错误信息
        """
        try:
            column = getattr(self.model, column_name, None)
            if column is None:
                return Failure(Exception(f"Column {column_name} not found in model {self.model}"))
            result = await db.execute(
                select(self.model).filter(column == value)
            )
            obj = result.scalar_one_or_none()
            if obj:
                return Success(obj)
            return Failure(NotExistence(NotExistenceData(model=self.model, filter_by=f"{self.model}.{column_name} == {value}")))
        except Exception as e:
            return Failure(Exception(f"failed to check existence by column: {e}"))

    @future
    async def get_with_lock(self, db: SQLAlchemyAsyncSession, id: str) -> ResultE[ModelType]:
        """
        根据ID获取记录（带锁）。
        :param db: 异步数据库会话
        :param id: 记录ID
        :return: 数据库对象或None（如果未找到）
        """
        try:
            result = await db.execute(
                select(self.model)
                .filter(self.model.id == id)
                .with_for_update(nowait=False, skip_locked=True)
            )
            obj = result.scalar_one_or_none()
            if obj:
                return Success(obj)
            else:
                raise Exception(f"no {type(self.model)} has id {id}")
        except Exception as e:
            return Failure(Exception(f"failed to get by id: {e}"))

    @future
    async def update_with_lock(
        self, db: SQLAlchemyAsyncSession, *, db_obj: ModelType, obj_in: UpdateSchemaType
    ) -> ResultE[ModelType]:
        """
        带锁更新记录（不提交事务）。
        :param db: 异步数据库会话
        :param db_obj: 需要更新的数据库对象
        :param obj_in: 更新数据的输入模式
        :return: 更新后的数据库对象或错误信息
        """
        try:
            # 将输入数据应用到数据库对象
            obj_data: dict[str, Any] = obj_in.model_dump(exclude_unset=True)
            for key, value in obj_data.items():
                setattr(db_obj, key, value)

            db.add(db_obj)
            await db.flush()
            await db.refresh(db_obj)

            return Success(db_obj)
        except Exception as e:
            await db.rollback()  # 发生异常时回滚事务
            return Failure(Exception(f"Failed to update {type(self.model)} for id {db_obj}: {e}"))

    @future
    async def get_by_ids(self, db: SQLAlchemyAsyncSession, ids: Sequence[str]) -> ResultE[Sequence[ModelType]]:
        """
        根据ID列表获取多条记录。
        :param db: 异步数据库会话
        :param ids: 记录ID列表
        :return: 记录列表
        """
        try:
            result = await db.execute(
                select(self.model).filter(self.model.id.in_(ids))
            )
            objs = result.scalars().all()
            return Success(objs)
        except Exception as e:
            return Failure(Exception(f"failed to get by ids: {e}"))

    @future
    async def count(self, db: SQLAlchemyAsyncSession) -> ResultE[int]:
        """
        获取总记录数。
        :param db: 异步数据库会话
        :return: 记录总数
        """
        try:
            result = await db.execute(select(func.count()).select_from(self.model))
            count = result.scalar()
            if count is None:
                return Failure(Exception(f"invalid sql aggregate query"))
            return Success(count)
        except Exception as e:
            return Failure(Exception(f"failed to count: {e}"))
