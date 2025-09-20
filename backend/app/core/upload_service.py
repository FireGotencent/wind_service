 #app/services/file_upload_service.py
import os
import re
import shutil
import uuid
import zipfile

from io import BytesIO
from pathlib import Path
from typing import Callable
from fastapi import UploadFile, HTTPException, status, Depends
from sqlalchemy.orm import Session

from app.utils import logger, settings
from app.models.upload_models import UploadedFile
from app.api.deps import get_minio, MinioBucket, Bucket
from returns.result import ResultE, Success, safe, Failure
from returns.pipeline import is_successful

from .common_service import CommonService

class FileService(CommonService[UploadedFile, UploadedFile, UploadedFile]):
    pass

zip_service = FileService(UploadedFile)


def is_zip_file(file: ZipFile) -> bool:
    """
    判断上传的文件是否为 ZIP 格式。

    参数:
        file (UploadFile): 用户上传的文件对象。

    返回:
        bool: 如果是 ZIP 文件返回 True，否则返回 False。
    """
    try:
        # 读取文件内容
        content = file.file.read()

        # 使用 BytesIO 将内容包装为类似文件的对象
        with BytesIO(content) as buffer:
            # 使用 zipfile 检查是否为有效的 ZIP 文件
            is_zip = zipfile.is_zipfile(buffer)
            return content if is_zip else False
    except Exception:
        # 如果出现异常（如读取失败），返回 False
        return False
    finally:
        # 确保文件指针重置到开头，以便后续使用
        file.file.seek(0)

def increment_suffix(input_string: str, suffix: str) -> str:
    """
    检查字符串是否以 "(数字).suffix" 结尾。
    如果不是，则添加 "(1)"；
    如果是，则将括号中的数字增加 1。

    :param input_string: 输入字符串
    :param suffix: 文件后缀（如 "txt"）
    :return: 修改后的字符串
    """
    # 定义正则表达式，匹配以 "(数字).suffix" 结尾的字符串
    pattern = rf"\((\d+)\)\.{suffix}$"
    match = re.search(pattern, input_string)

    if match:
        print("match")
        # 如果匹配成功，提取括号中的数字
        current_number = int(match.group(1))
        # 将数字递增 1
        new_number = current_number + 1
        # 替换原字符串中括号内的数字
        return re.sub(pattern, f"({new_number}).{suffix}", input_string)
    elif input_string.endswith(f".{suffix}"):
        return f"{input_string[: -len(suffix)-1]}(1).{suffix}"
    else:
        print("match end not")
        # 如果不匹配，直接在字符串末尾追加 "(1)"
        return f"{input_string}(1).{suffix}"


def get_path_in_bucket(name: str, suffix: str, exist_in_bucket: Callable[[str], bool | None]) -> str:
    location = name
    while exist_in_bucket(location):
        location = increment_suffix(location, suffix)
    return location

def save_uploaded_file(filename: str, content: bytes, BUCKET: Bucket, suffix: str = 'zip') -> ResultE[UploadedFile]:
    # MAX_FILE_NUM_PER_USER = int(os.environ.get('MAX_FILE_NUM_PER_USER', 0))
    path = get_path_in_bucket(
        filename,
        suffix,
        lambda loc: BUCKET.obj_exist(settings.MINIO["data_source_bucket"], loc)
    )
    return ResultE.do(
        UploadedFile(
            file_path=result.object_name,
            file_size=len(content),
            file_hash=result.etag
        )
        for result in BUCKET.put(settings.MINIO["data_source_bucket"], path, content)
    )


class AvaiableFile:
    def __init__(self, upload_file: UploadFile):
        self.upload_file = upload_file

    @property
    def file_name(self) -> str:
        return self.upload_file.filename

    @staticmethod
    def construct(upload_file: UploadFile) -> ResultE['AvaiableFile']:
        filename: str = upload_file.filename
        match filename:
            case _ if filename.endswith(".zip"):
                return Success(ZipFile(upload_file))
            case _ if filename.endswith(".tar"):
                return Success(TarFile(upload_file))
            case _:
                return Failure(Exception("not supported filetype"))

    def file_type(self) -> str:
        raise NotImplementedError()
        return ""

class ZipFile(AvaiableFile):
    def file_type(self):
        return "zip"

class TarFile(AvaiableFile):
    def file_type(self):
        return "tar"

def process_folder_upload(file: AvaiableFile, content: bytes, db: Session, BUCKET: Bucket) -> ResultE[UploadedFile]:
    """处理文件夹上传的完整流程"""
    return ResultE.do(
        zip_info
        for uploaded_zip in save_uploaded_file(file.file_name, content, BUCKET).alt(lambda err: Exception(f"failed to save file due to {err}"))
        for zip_info in zip_service.create(db, uploaded_zip)
    )

