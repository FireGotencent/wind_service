from collections.abc import Generator
from typing import Annotated
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status, Body
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session
from contextlib import contextmanager

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.core.minio import MinioBucket
from app.core.type_alias import is_successful, result_into_response, unwrap_result, ResultE, Optional
from app.utils import logger
from app.models import TokenPayload, User, TableBase
from app.services.common_service import CommonService

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)


def get_db() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session

@contextmanager
def get_db_with_lock(service: CommonService, id: str) -> Generator[tuple[Session, ResultE[TableBase]], None, None]:
    with Session(engine) as session:
        session.begin()  # 显式开启事务
        try:
            obj = service.get_with_lock(session, id)\
                .alt(lambda e: Exception(f"failed to getlock of id: {id}"))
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


def EnsureExist(Item: type[TableBase], column: str, alias='id', ensure_nonexist=False):
    def exist(ignore_me: Optional[str] = Body(alias=alias), db: Session = Depends(get_db)):
        common_service = CommonService(Item)
        res = common_service.exists_by_column(db, column, ignore_me)
        if ensure_nonexist and is_successful(res):
            raise HTTPException(status_code=409, detail=f"Existing value {ignore_me} found, not allowed!")
        elif not is_successful(res):
            raise HTTPException(status_code=404, detail=f"no value {ignore_me} found, {res.failure()}")
        return result_into_response(res)
    return exist
