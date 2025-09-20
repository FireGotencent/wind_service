from typing import TypeVar, Generic, List
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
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

"""
1. **初始化**  
   在使用 `CommonService` 时，需要传入一个数据库模型类作为泛型参数。例如：
   ```python
   from app.models.example_model import ExampleModel
   from app.schemas.example_schema import ExampleCreate, ExampleUpdate

   example_service = CommonService[ExampleModel, ExampleCreate, ExampleUpdate](model=ExampleModel)
   ```

2. **创建记录**  
   调用 `create` 方法，传入数据库会话和创建数据的输入模式：
   ```python
   result = example_service.create(db=db, obj_in=example_create_schema)
   if is_successful(result):
       created_obj = result.unwrap()
   else:
       error = result.failure()
   ```

3. **查询记录**  
   - 根据ID查询：`get` 方法。
   - 查询多条记录：`get_multi` 方法。

4. **更新记录**  
   调用 `update` 方法，传入需要更新的数据库对象和更新数据的输入模式。

5. **删除记录**  
   调用 `delete` 方法，传入记录ID。

### 设计特点

- **单例模式**：通过 `__new__` 方法实现单例，确保全局只有一个 `CommonService` 实例。
- **泛型支持**：通过 `Generic` 支持不同的模型和模式，增强代码复用性。
- **异常处理**：使用 `returns.result` 提供统一的错误处理机制，便于后续逻辑处理。
- **事务管理**：在 `create`、`update` 和 `delete` 方法中添加了事务回滚机制，确保数据一致性。

如果有其他需求或需要进一步扩展，请随时告知！
"""
