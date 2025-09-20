from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status

from returns.result import Success, Failure, ResultE, safe
from returns.pipeline import is_successful
from typing import Optional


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
