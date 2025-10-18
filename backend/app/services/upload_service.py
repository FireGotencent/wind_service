#!/usr/bin/env python3
import os
import re
import shutil
import uuid
import zipfile
import tarfile
import tempfile
import aiofiles
import asyncio
import anyio

from zipstream import AioZipStream
from dataclasses import dataclass
from pydantic import BaseModel
from contextlib import asynccontextmanager, contextmanager, AsyncExitStack
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Callable
from fastapi import UploadFile, HTTPException, status, Depends, Body
from sqlalchemy.sql.operators import op
from anyio.to_thread import run_sync

from app.utils import logger, settings
from app.models.upload_models import UploadedFile
from app.api.deps import get_minio, MinioBucket, Bucket, AsyncSession, get_async_db
from app.core.type_alias import ResultE, Success, safe, Failure, future, Any, IO, Optional, Future, ReaderFutureResultE, Reader, Fold, IOResultE
from app.core.type_alias import ResultE, unwrap_result, result_into_response, is_successful, future_result_into_response, FutureResultE
from app.core.minio      import TempMinioFile, MinioBucket

from .common_service import CommonService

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
        # 如果匹配成功，提取括号中的数字
        current_number = int(match.group(1))
        # 将数字递增 1
        new_number = current_number + 1
        # 替换原字符串中括号内的数字
        return re.sub(pattern, f"({new_number}).{suffix}", input_string)
    elif input_string.endswith(f".{suffix}"):
        return f"{input_string[: -len(suffix)-1]}(1).{suffix}"
    else:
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
    def __init__(
        self,
        upload_file: Optional[UploadFile] = None,
        uploaded_file: Optional[UploadedFile] = None
    ):
        self.upload_file = upload_file
        self.uploaded_file = uploaded_file

    @property
    def file_name(self) -> str:
        if self.uploaded_file:
            return Path(self.uploaded_file.file_path).name
        logger.info(f"{self.upload_file}")
        return self.upload_file.filename

    @property
    def file_path(self) -> str:
        if self.uploaded_file:
            return self.uploaded_file.file_path
        return self.upload_file.filename

    @staticmethod
    def construct(upload_file: UploadFile) -> ResultE['AvaiableFile']:
        filename: str = upload_file.filename
        match filename:
            case _ if filename.endswith(".zip"):
                return ZipFile.construct_veirfy(upload_file).map(ZipFile)
            case _ if filename.endswith(".tar"):
                return TarFile.construct_veirfy(upload_file).map(TarFile)
            case _:
                return Failure(Exception("not supported filetype"))

    @staticmethod
    def construct_from_db(uploaded_file: UploadedFile) -> ResultE['AvaiableFile']:
        filename: str = uploaded_file.file_path
        match filename:
            case _ if filename.endswith(".zip"):
                return ZipFile.construct_db_veirfy(uploaded_file).map(lambda file: ZipFile(uploaded_file=file))
            case _ if filename.endswith(".tar"):
                return TarFile.construct_db_veirfy(uploaded_file).map(lambda file: TarFile(uploaded_file=file))
            case _:
                return Failure(Exception("not supported filetype"))

    @classmethod
    def construct_from_db_multi(cls, uploaded_files: list[UploadedFile]) -> list['AvaiableFile']:
        return result_into_response(
            Fold.collect(
                [
                    cls.construct_from_db(uploadfile)
                    for uploadfile in uploaded_files
                ],
                ResultE.from_value([])
            )
        )

    def read_content(self) -> ResultE[bytes]:
        raise NotImplementedError()

    async def async_read_as_stream(self, size: int):
        while True:
            chunk = await self.upload_file.read(size)
            if chunk:
                yield chunk
            else:
                break

    def file_type(self) -> str:
        raise NotImplementedError()

    def list_meta(self, handle: IO) -> Future[ResultE[Any]]:
        raise NotImplementedError()

    def pre_call(self, handle: IO, dir: str) -> Future[ResultE[Any]]:
        raise NotImplementedError()

    def after_call(self, handle: IO, dir: str) -> Future[ResultE[Any]]:
        raise NotImplementedError()

    @classmethod
    def construct_veirfy(cls, uploadfile: UploadFile) -> ResultE[UploadFile]:
        return ResultE.from_value(uploadfile)

    @classmethod
    def construct_db_veirfy(cls, uploadfile: UploadedFile) -> ResultE[UploadedFile]:
        return ResultE.from_value(uploadfile)

class ZipFile(AvaiableFile):

    def file_type(self):
        return "zip"

    @safe
    def read_content(self) -> bytes:
        """
        判断上传的文件是否为 ZIP 格式。

        参数:
            file (UploadFile): 用户上传的文件对象。

        返回:
            bool: 如果是 ZIP 文件返回 True，否则返回 False。
        """
        # 读取文件内容
        content = self.upload_file.file.read()

        # 使用 BytesIO 将内容包装为类似文件的对象
        with BytesIO(content) as buffer:
            # 使用 zipfile 检查是否为有效的 ZIP 文件
            is_zip = zipfile.is_zipfile(buffer)
            if not is_zip:
                raise Exception(f"{self.file_name} is not valid {self.file_type()} file")
            return content


    def _list_meta(self, handle: IO) -> ResultE[list[Any]]:
        try:
            with zipfile.ZipFile(handle, 'r') as zip_file:
                return Success([
                    {
                        'filename': file_name,
                        'file_size': file_info.file_size,  # 未压缩大小
                        'compress_size': file_info.compress_size,  # 压缩后大小
                        'compress_ratio': round((1 - file_info.compress_size / file_info.file_size) * 100, 2)
                                        if file_info.file_size > 0 else 0,  # 压缩率
                        'last_modified': safe(datetime)(*file_info.date_time).lash(lambda _: Success(None)).unwrap(),  # 最后修改时间
                        'crc32': hex(file_info.CRC),  # CRC32校验值
                        'is_dir': file_name.endswith('/'),  # 是否是目录
                        'comment': file_info.comment.decode('utf-8', errors='ignore') if file_info.comment else '',  # 文件注释
                        'compress_type': file_info.compress_type,  # 压缩类型
                        'create_system': file_info.create_system,  # 创建系统
                        'create_version': file_info.create_version,  # 创建版本
                        'extract_version': file_info.extract_version,  # 解压所需版本
                        'flag_bits': file_info.flag_bits,  # 标志位
                        'internal_attr': file_info.internal_attr,  # 内部属性
                        'external_attr': file_info.external_attr,  # 外部属性
                        'header_offset': file_info.header_offset,  # 文件头偏移量
                    }

                    for file_name in zip_file.namelist()
                    for file_info in (zip_file.getinfo(file_name),)
                ])

        except Exception as e:
            return Failure(RuntimeError(f"读取zip文件时发生错误: {str(e)}"))

    @future
    async def list_meta(self, handle: IO) -> ResultE[list[Any]]:
        return await run_sync(self._list_meta, handle)

    @safe
    def extract(self, handle: IO, dir: str) -> list[str]:
        with zipfile.ZipFile(handle, 'r') as zip_ref:
            zip_ref.extractall(dir)
            res = zip_ref.namelist()
            logger.info(f"{res = }")
            return res

    @staticmethod
    @future
    async def async_compress(source_dir: str, output_zip_path: str):
        with open(output_zip_path, "wb+") as f:
            return await run_sync(
                safe(ZipFile.compress),
                f,
                source_dir
            )

    @staticmethod
    @safe
    def compress(handle: IO, dir: str) -> int:
        """
        将指定目录下的所有文件压缩成 zip 并写入文件句柄

        Args:
            dir: 目录路径（字符串或 Path 对象）
            handle: 文件句柄（必须是二进制写入模式）

        Returns:
            int: 写入的字节数
        """
        # 转换为 Path 对象
        dir_path = Path(dir)
        # 检查目录是否存在
        if not dir_path.exists():
            raise FileNotFoundError(f"目录不存在: {dir_path}")

        if not dir_path.is_dir():
            raise NotADirectoryError(f"路径不是目录: {dir_path}")

        try:
            # 创建 zip 文件并写入文件句柄
            with zipfile.ZipFile(handle, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # 遍历目录中的所有文件（包括子目录）
                for path in dir_path.iterdir():
                    if Path(handle.name).name == path.name:
                        continue
                    if path.is_file():
                        # 计算在 zip 文件中的相对路径
                        arcname = path.relative_to(dir_path)
                        # 将文件添加到 zip 中
                        zipf.write(path, arcname)
                        logger.info(f"add {path} to zip file")
                    else:
                        logger.info(f"{Path(handle.name) = }")
        except Exception as e:
            logger.error(f"{e = }")
            raise e
        return 0

    @future
    async def pre_call(self, handle: IO, dir: str) -> ResultE[list[str]]:
        return await run_sync(self.extract, handle, dir)

    @future
    async def after_call(self, handle: IO, dir: str) -> ResultE[Any]:
        bucket = safe(MinioBucket)()
        if not is_successful(bucket):
            return bucket

        return (await FutureResultE.do(
            b
            async for _ in FutureResultE.from_typecast(Future(
                run_sync(self.compress, handle, dir)
                )
            )
            async for b in FutureResultE.from_typecast(Future(
                    run_sync(
                        bucket.unwrap().fput,
                        settings.MINIO["data_source_bucket"],
                        self.file_name,
                        handle.name
                    )
                )
            )
        ))._inner_value


class TarFile(AvaiableFile):
    def file_type(self):
        return "tar"

    def is_valid_file(self) -> bool:
        return True

    @safe
    def read_content(self) -> bytes:
        return self.upload_file.file.read()

    def _list_meta(self, handle: IO) -> ResultE[Any]:
        try:
            # 使用tarfile模块打开tar文件
            with tarfile.open(fileobj=handle, mode='r:*') as tar:
                # 获取tar文件中的所有成员
                return Success([
                    {
                        **member.get_info(),
                        'mtime_timestamp': member.mtime,
                        'is_file': member.isfile(),
                        'is_dir': member.isdir(),
                        'is_link': member.issym() or member.islnk(),
                        'pax_headers': getattr(member, 'pax_headers', {}),
                    }
                    for member in tar.getmembers()
                ])

        except tarfile.ReadError:
            return Failure(ValueError("文件不是有效的tar格式"))
        except Exception as e:
            return Failure(RuntimeError(f"读取tar文件时发生错误: {str(e)}"))

    @future
    async def list_meta(self, handle: IO) -> ResultE[Any]:
        """
        获取tar或tar.gz文件中所有文件的元数据

        参数:
        handle: 以rb+模式打开的tar/tar.gz文件句柄

        返回:
        list: 包含所有文件元数据的字典列表
        """
        return await run_sync(self._list_meta, handle)

    @staticmethod
    def from_upload_file(file: UploadFile):
        if ( (not file.filename)
            or not (
                file.filename.endswith(".tar")
                or file.filename.endswith(".tar.gz")
            )
            or (not tarfile.is_tarfile(file.file))):
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail=f"invalid tar file {file.filename}"
            )
        file.file.seek(0, 0)
        return TarFile(upload_file=file)

    @staticmethod
    def add_file_to_tar(file_handle: IO, tar_handle, arcname=None):
        """
        将文件添加到tar文件中

        参数:
        file_handle: 已打开的本地文件句柄
        tar_handle: 已打开的tarfile句柄（需要以写入模式打开）
        arcname: 文件在tar文件中的路径和名称，如果为None则使用原文件名
        """
        # 获取当前文件指针位置
        current_position = file_handle.tell()

        # 将文件指针重置到开头，确保读取完整文件内容
        file_handle.seek(0)

        try:
            # 如果未指定tar内的文件名，使用原文件名
            if arcname is None:
                # 从文件句柄的name属性获取文件名，如果不存在则使用默认名
                if hasattr(file_handle, 'name'):
                    arcname = os.path.basename(file_handle.name)
                else:
                    arcname = 'file_content'

            # 获取文件信息
            file_info = tar_handle.gettarinfo(arcname=arcname, fileobj=file_handle)

            # 将文件添加到tar中
            tar_handle.addfile(file_info, file_handle)

        finally:
            # 恢复文件指针到原始位置
            file_handle.seek(current_position)

    @future
    async def pre_call(self, handle: IO, dir: str) -> ResultE[Any]:
        return Success(1)

def upload_file(file: AvaiableFile, BUCKET: Bucket) -> ResultE[UploadedFile]:
    return ResultE.do(
        uploaded_file
        for content in file.read_content()
        for uploaded_file in save_uploaded_file(
            file.file_name,
            content,
            BUCKET,
            file.file_type()
        ).alt(lambda err: Exception(f"failed to save file due to {err}"))
    )

def process_folder_upload(file: AvaiableFile, db: AsyncSession, BUCKET: Bucket) -> FutureResultE[UploadedFile]:
    return FutureResultE.do(
        file_info
        async for uploaded_file in FutureResultE.from_result(upload_file(file, BUCKET))
        async for file_info in FutureResultE.from_typecast(file_service.create(db, uploaded_file))
    )


class FileService(CommonService[UploadedFile, UploadedFile, UploadedFile]):

    def get_avaiable_file(self, db: AsyncSession, file_id: str) -> FutureResultE[Any]:
        return FutureResultE.from_typecast(
            self.get(db, file_id)
            .map(lambda res: res.bind(AvaiableFile.construct_from_db))
        )

    def upload_file_stream(
        self,
        db: AsyncSession,
        BUCKET: MinioBucket,
        file: UploadFile,
        bucket_name: str,
        object_name: str,
    ):
        return FutureResultE.do(
            update
            async for avaiablefile  in FutureResultE.from_result(AvaiableFile.construct(file))
            async for _             in FutureResultE.from_typecast(BUCKET.async_put_stream(bucket_name, object_name, avaiablefile.async_read_as_stream(20 * 1024 * 1024)))
            async for uploaded_file in FutureResultE.from_typecast(
                self.create(db, UploadedFile(
                    file_path=avaiablefile.file_path,
                    file_size=0,
                    file_hash='',
                ))
            )
            async for update        in self.update_meta(db, BUCKET, uploaded_file)
        )

    @future
    async def list_meta(self, BUCKET: MinioBucket, file: AvaiableFile) -> ResultE[Any]:
        async with TempMinioFile(
            BUCKET,
            settings.MINIO["data_source_bucket"],
            file.file_name,
            mode="rb+"
        ) as result_f:
            if not is_successful(result_f):
                return result_f.alt(lambda err: Exception(f"failed to open {file.file_name}: {err}"))
            handle = unwrap_result(result_f)
            return (await file
                    .list_meta(handle)
                    .awaitable()
            )._inner_value

    def update_meta(self, db: AsyncSession, BUCKET: MinioBucket, file: UploadedFile) -> FutureResultE[UploadedFile]:
        def new_obj(obj, size, etag):
            obj.file_size = size
            obj.file_hash = etag
            return obj
        return FutureResultE.do(
            final
            async for meta in FutureResultE.from_typecast(BUCKET.get_object_metadata(
            settings.MINIO["data_source_bucket"],
            file.file_path
            ))
            async for final in FutureResultE.from_typecast(
            self.update(
                db,
                db_obj=file,
                obj_in=new_obj(file, size=meta["size"], etag=meta["etag"])
                )
            )
        )

    @staticmethod
    async def save_upload_file(file_path: str, upload_file: UploadFile):
        async with aiofiles.open(file_path, 'wb+') as f:
            while True:
                chunk = await upload_file.read(8192)
                if chunk:
                    await f.write(chunk)
                else:
                    break

    def put_file_to_archive(self, BUCKET: MinioBucket, file: AvaiableFile, upload_file: UploadFile):
        @future
        async def _put_file(update) -> ResultE[Any]:
            try:
                async with open_archive_fs(
                    file,
                    BUCKET,
                    settings.MINIO["data_source_bucket"],
                    file.file_name,
                    mode='rb+',
                    update=update
                ) as dir_res:
                    if not is_successful(dir_res):
                        return dir_res
                    dir = dir_res.unwrap()
                    await self.save_upload_file(str(dir) + '/' + Path(str(upload_file.filename)).name, upload_file)
                    return Success(None)
            except Exception as e:
                return Failure(Exception(f"failed to put file {file.file_path}:  {e}"))
        return Reader(_put_file)

    def upload_local_file(self, db: AsyncSession, BUCKET: MinioBucket, bucket_name: str, object_name: str, file_path: str):
        return FutureResultE.do(
            file_info
            async for _         in FutureResultE.from_typecast(BUCKET.async_fput(bucket_name, object_name, file_path))
            async for meta      in FutureResultE.from_typecast(BUCKET.get_object_metadata(bucket_name, object_name))
            async for file_info in FutureResultE.from_typecast(
                file_service.create(
                    db,
                    UploadedFile(file_path=object_name, file_size=meta["size"], file_hash=meta["etag"])
                )
            )
        )

    @future
    async def upload_local_dir_as_zip(self, db: AsyncSession, BUCKET: MinioBucket, bucket_name: str, object_name: str, dir_path: str):
        with tempfile.TemporaryDirectory(dir=settings.backend_temp_dir) as tempdir:
            tempdir_path = Path(tempdir)
            return (await FutureResultE.do(
                uploaded_file
                async for _ in FutureResultE.from_typecast(ZipFile.async_compress(dir_path, tempdir_path / 'output.zip'))
                async for uploaded_file in self.upload_local_file(
                    db,
                    BUCKET,
                    bucket_name,
                    get_path_in_bucket(object_name, "zip", lambda loc: BUCKET.obj_exist(settings.MINIO["data_source_bucket"], loc)),
                    str(tempdir_path  / 'output.zip')
                )
            ).awaitable())._inner_value


file_service = FileService(UploadedFile)


@asynccontextmanager
async def open_archive_fs(
    file: AvaiableFile,
    minio_bucket: MinioBucket,
    bucket_name: str,
    object_name: str,
    mode: str = "rb+",
    update: Optional[Callable[[Any], Any]] = None
):
    """
    异步上下文管理器，用于下载、解压归档文件，处理后再重新打包上传到MinIO

    Args:
        minio_bucket: MinioBucket实例
        bucket_name: MinIO存储桶名称
        object_name: 归档文件在MinIO中的对象名称
        local_dir: 本地目录，用于存储下载的归档文件
        extract_dir: 解压目录，用于存储解压后的文件
        upload_object_name: 重新上传的对象名称，如果为None则使用原始名称

    Yields:
        ResultE[str]: 解压后的目录路径
    """
    try:
        with tempfile.TemporaryDirectory(dir=settings.backend_temp_dir) as tempdir:
            # 使用TempMinioFile下载归档文件
            async with TempMinioFile(
                minio_bucket,
                bucket_name,
                object_name,
                tempdir,
                mode=mode
            ) as file_handle:
                if not is_successful(res :=
                    await FutureResultE.do(
                        handle
                        async for handle in FutureResultE.from_result(file_handle)
                        async for _      in FutureResultE.from_typecast(file.pre_call(handle, tempdir))
                    ).awaitable()
                ):
                    yield res
                    return
                handle = res.unwrap()._inner_value
                handle.seek(0)
                yield Success(tempdir)


            if update is not None:
                with tempfile.NamedTemporaryFile("wb+", dir=settings.backend_temp_dir) as f:
                    unwrap_result(
                        (
                            await FutureResultE.do(
                                obj
                                async for res in FutureResultE.from_typecast(file.after_call(f,  tempdir))
                                async for obj in FutureResultE.from_typecast(update(res))
                            ).awaitable()
                        )._inner_value
                    )

    except Exception as e:
        logger.error(f"Error in open_archive_fs context: {e}")
        logger.error(f"{file = }")
        raise Exception(f"in context open_archive_fs failed for: {type(e)} {e}")
        # yield Failure(e)

@asynccontextmanager
async def async_tempfile(mode="wb+", as_handle=True):
    with tempfile.NamedTemporaryFile("w+", delete=False) as temp:
        temp_path = temp.name
    if as_handle:
        async with await anyio.open_file(temp_path, mode) as f:
            yield f
    else:
        yield temp_path

    Path(temp_path).unlink()

@asynccontextmanager
async def async_uploadfile_as_temp_handle(upload_file: UploadFile, chunk_size=8192):
    async with async_tempfile("wb+") as f:
        while True:
            chunk = await upload_file.read(chunk_size)
            if chunk:
                await f.write(chunk)
            else:
                break
        yield f

@contextmanager
def uploadfile_as_temp_handle(upload_file: UploadFile, chunk_size=8192):
    with tempfile.NamedTemporaryFile("wb+", delete=False) as temp:
        temp.write(upload_file.file.read())
        temp.seek(0)
        yield temp


@dataclass
class FileVolumeMapping:
    file: AvaiableFile
    container_path: str
    mode:           str = "rw"

class FileVolumeMappingArg(BaseModel):
    file_id: str
    container_path: str
    mode:           str = "rw"

async def archive_file_mapping(
    db: AsyncSession = Depends(get_async_db),
    volume_mappings: list[FileVolumeMappingArg] = Body(...),
) -> list[FileVolumeMapping]:
    files = result_into_response(
        (await file_service.get_multi(db, [mapping.file_id for mapping in volume_mappings]).awaitable())._inner_value
    )
    return [
        FileVolumeMapping(
            file=unwrap_result(AvaiableFile.construct_from_db(file)),
            container_path=mapping.container_path,
            mode=mapping.mode,
        )
        for file, mapping in zip(files, volume_mappings)
    ]

@asynccontextmanager
async def async_multi_context(contexts):
    async with AsyncExitStack() as stack:
        contexts = await asyncio.gather(*( stack.enter_async_context(context) for context in contexts ))
        yield contexts

@asynccontextmanager
async def open_multi_archive_fs(
    minio_bucket: MinioBucket,
    archive_infos: list[FileVolumeMapping],
    update: Optional[Callable[[Any], Any]] = None
):
    async with async_multi_context(
            open_archive_fs(
                minio_bucket=minio_bucket,
                file=archive_info.file,
                bucket_name=settings.MINIO["data_source_bucket"],
                object_name=archive_info.file.file_name,
                update=update,
            )
            for archive_info in archive_infos
    ) as files:
        yield Fold.collect(files, ResultE.from_value([])).map(lambda dirs:{
            archive.file.file_name: Path(dir) / archive.file.file_name
            for dir, archive in zip(dirs, archive_infos)
        })

