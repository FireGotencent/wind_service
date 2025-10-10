from functools import wraps
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from app.utils import logger

from returns.result import Success, Failure, ResultE, safe
from returns.future import future_safe, FutureResultE, FutureSuccess, FutureFailure
from returns.future import asyncify, future, Future
from returns.pipeline import is_successful as _is_successful
from returns.pointfree import bind
from returns.context import ReaderFutureResultE, Reader
from returns.iterables import Fold
from returns.io import IOResultE
from typing import Optional, Any, IO


DEBUG = False
def is_successful(x):
    if DEBUG:
        return True
    res = _is_successful(x)
    if not res and DEBUG:
        logger.info(f"found unsuccessful container: {x}")
    return res

def unwrap_result(container, exception_format=lambda x: x):
    if not is_successful(container):
        raise exception_format(container.failure())
    return container.unwrap()

def result_into_response(container):
    return unwrap_result(
        container,
        lambda err: HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(err)
        )
    )

async def future_result_into_response(container: FutureResultE | Future[ResultE[Any]]):
    return result_into_response((await container.awaitable())._inner_value)
