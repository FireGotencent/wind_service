from collections.abc import Generator
from typing import Annotated, AsyncGenerator
from dataclasses import dataclass

import jwt
import anyio
from fastapi import Depends, HTTPException, status, Body, Query, Path
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session
from contextlib import contextmanager, asynccontextmanager
from typing import Any

from app.core import security
from app.core.config import settings
from app.core.db import AsyncSessionLocal, engine, Session, AsyncSession
from app.core.minio import MinioBucket
from app.core.type_alias import is_successful, result_into_response, unwrap_result, ResultE, Optional, asyncify, future_result_into_response
from app.utils import logger
from app.models import TokenPayload, User, TableBase
from app.services.common_service import CommonService

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)

async def get_db():
    # async with AsyncSessionLocal() as session:
        # yield session
    with Session(engine) as session:
        yield session

async def get_async_db():
    async with AsyncSessionLocal() as session:
        yield session
    # yield AsyncSessionLocal()

@asynccontextmanager
async def async_get_db_with_lock(service: CommonService, id: str) -> AsyncGenerator[tuple[AsyncSession, ResultE[TableBase]], None]:
    # async with AsyncSessionLocal() as session:
    session = AsyncSessionLocal()
    session.begin()  # 显式开启事务
    try:
        obj = (await service.get_with_lock(session, id))._inner_value\
            .alt(lambda e: Exception(f"failed to getlock of id: {id}"))
        # logger.info(f"get lock id: {id}")
        yield session, obj
    finally:
        await session.commit()
        await session.close()

@contextmanager
def get_db_with_lock(service: CommonService, id: str) -> Generator[tuple[Session, ResultE[TableBase]], None, None]:
    with Session(engine) as session:
        session.begin()  # 显式开启事务
        try:
            obj = service.get_with_lock(session, id)\
                .alt(lambda e: Exception(f"failed to getlock of id: {id}"))
            logger.info(f"get lock id: {id}")
            yield session, obj
        finally:
            session.commit()
            session.close()


def get_minio() -> Generator[MinioBucket, None, None]:
    yield MinioBucket()


Bucket = Annotated[MinioBucket, Depends(get_minio)]
SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def get_current_user(session: SessionDep, token: TokenDep) -> User:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (InvalidTokenError, ValidationError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        )
    user = session.get(User, token_data.sub)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_active_superuser(current_user: CurrentUser) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user


def EnsureExist(Item: type[TableBase], column: str, alias='id', ensure_nonexist=False, filter=asyncify(lambda _, x: x), depends_map=lambda x:x, **kwargs):
    async def exist(ignore_me: Optional[Any] = Body(alias=alias, **kwargs), db: AsyncSession = Depends(get_async_db)):
        logger.error(f"{ignore_me = }")
        ignore_me = depends_map(ignore_me)
        if ignore_me is None:
            return None
        else:
            common_service = CommonService(Item)
            res = (await (common_service.exists_by_column(db, column, ignore_me).awaitable()))._inner_value
        if ensure_nonexist:
            if is_successful(res):
                raise HTTPException(status_code=409, detail=f"Existing value {ignore_me} found, not allowed!")
            return None
        else:
            if not is_successful(res):
                raise HTTPException(status_code=404, detail=f"no value {ignore_me} found, {res.failure()}")
            obj = res.unwrap()
            return await filter(db, obj)
    return exist

def EnsureMultiExist(Item: type[TableBase], alias='ignore_me', ensure_nonexist=False, filter=asyncify(lambda _, x: x), ignore_missing_obj=False):
    async def exist(ignore_me: list[str] = Body(alias=alias), db: AsyncSession = Depends(get_async_db)):
        common_service = CommonService(Item)
        res = (await (common_service.get_multi(db, ignore_me, ignore_missing_obj=ignore_missing_obj).awaitable()))._inner_value
        if ensure_nonexist:
            if is_successful(res):
                raise HTTPException(status_code=409, detail=f"Existing value {ignore_me} found, not allowed!")
            return None
        else:
            if not is_successful(res):
                raise HTTPException(status_code=404, detail=f"no value {ignore_me} found, {res.failure()}")
            obj = res.unwrap()
            return await filter(db, obj)
    return exist

def EnsureArgExist(Item: type[TableBase], column: str, alias='id', ensure_nonexist=False, **kwargs):
    async def exist(ignore_me: Optional[str] = Query(alias=alias), db: AsyncSession = Depends(get_async_db)):
        return await EnsureExist(
            Item,
            column,
            alias,
            ensure_nonexist,
            **kwargs
        )(ignore_me, db)
    return exist

def EnsurePathExist(Item: type[TableBase], column: str, alias='id', ensure_nonexist=False, **kwargs):
    async def exist(ignore_me: Optional[str] = Path(alias=alias), db: AsyncSession = Depends(get_async_db)):
        return await EnsureExist(
            Item,
            column,
            alias,
            ensure_nonexist,
            **kwargs
        )(ignore_me, db)
    return exist

