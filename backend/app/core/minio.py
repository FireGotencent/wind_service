import io
import time
import asyncio
import aiofiles
import aiofiles.os
import tempfile
import zipfile

from minio import Minio
from minio.error import S3Error
from io import BytesIO
from pathlib import Path
from typing import Optional, IO
from anyio.to_thread import run_sync

from app.core.config import settings
from app.core.type_alias import ResultE, safe, Success, Failure, future, future_safe
from app.core.type_alias import is_successful, Any, Fold, FutureResultE
from app.utils import logger




class MinioBucket:
    def __init__(self):
        self.conn: Minio = None
        self.__open__()

    def __open__(self):
        try:
            if self.conn:
                self.__close__()
        except Exception:
            pass

        try:
            self.conn = Minio(
                settings.MINIO["host"],
                access_key=settings.MINIO["user"],
                secret_key=settings.MINIO["password"],
                secure=False
            )
        except Exception:
            logger.exception(
                "Fail to connect %s " % settings.MINIO["host"])

    def __close__(self):
        del self.conn
        self.conn = None

    def health(self):
        bucket, fnm, binary = "txtxtxtxt1", "txtxtxtxt1", b"_t@@@1"
        if not self.conn.bucket_exists(bucket):
            self.conn.make_bucket(bucket)
        r = self.conn.put_object(bucket, fnm,
                                 BytesIO(binary),
                                 len(binary)
                                 )
        return r

    def put(self, bucket, fnm, binary) -> ResultE['ObjectWriteResult']:
        for _ in range(3):
            try:
                if not self.conn.bucket_exists(bucket):
                    self.conn.make_bucket(bucket)

                r = self.conn.put_object(bucket, fnm,
                                         BytesIO(binary),
                                         len(binary)
                                         )
                return Success(r)
            except Exception:
                logger.exception(f"Fail to put {bucket}/{fnm}:")
                self.__open__()
                time.sleep(1)
        return Failure(Exception(f"Fail to put {bucket}/{fnm}:"))

    def fput(self, bucket, fnm, file_path) -> ResultE['ObjectWriteResult']:
        for _ in range(3):
            try:
                if not self.conn.bucket_exists(bucket):
                    self.conn.make_bucket(bucket)

                return Success(self.conn.fput_object(
                    bucket_name=bucket,
                    object_name=fnm,
                    file_path=file_path,
                ))
            except Exception:
                logger.exception(f"Fail to put {bucket}/{fnm}:")
                self.__open__()
                time.sleep(1)
        return Failure(Exception(f"Fail to put {bucket}/{fnm}:"))

    @future
    async def async_fput(self, bucket, fnm, file_path, *args) -> ResultE['ObjectWriteResult']:
        for _ in range(3):
            try:
                if not self.conn.bucket_exists(bucket):
                    self.conn.make_bucket(bucket)

                return Success(await run_sync(
                self.conn.fput_object,
                    bucket,    # bucket_name=
                    fnm,       # object_name=
                    file_path, # file_path=
                    *args
                ))
            except Exception:
                logger.exception(f"Fail to put {bucket}/{fnm}:")
                self.__open__()
                await asyncio.sleep(1)
        return Failure(Exception(f"Fail to put {bucket}/{fnm}:"))

    @future
    async def async_put(self, bucket, fnm, binary, *args) -> ResultE['ObjectWriteResult']:
        for _ in range(3):
            try:
                if not self.conn.bucket_exists(bucket):
                    self.conn.make_bucket(bucket)

                return Success( await run_sync(
                    self.conn.put_object,
                    bucket,
                    fnm,
                    BytesIO(binary),
                    len(binary),
                    *args
                ))
            except Exception:
                logger.exception(f"Fail to put {bucket}/{fnm}:")
                self.__open__()
                await asyncio.sleep(1)
        return Failure(Exception(f"Fail to put {bucket}/{fnm}:"))

    @future_safe
    async def prepare_bucket(self, bucket: str):
        if not await run_sync(self.conn.bucket_exists, bucket):
            await run_sync(self.conn.make_bucket, bucket)

    @future
    async def async_put_stream(self, bucket, fnm, async_stream, *args):
        result = (await FutureResultE.do(
            _
            async for _ in self.prepare_bucket(bucket)
            async for _ in FutureResultE.from_typecast(self.async_put(bucket, fnm, b''))
        ).awaitable())._inner_value
        if not is_successful(result):
            return result
        return Fold.collect(
           [
                await run_sync(
                    safe(self.conn.append_object),
                    bucket,                            # bucket_name=
                    fnm,                               # object_name=
                    io.BytesIO(data),   # data=
                    len(data),                    # length=
                        None,
                        None,
                        None
                )
                async for data in async_stream
            ],
            ResultE.from_value([])
        )

    def rm(self, bucket, fnm):
        try:
            self.conn.remove_object(bucket, fnm)
        except Exception:
            logger.exception(f"Fail to remove {bucket}/{fnm}:")

    @safe
    def get(self, bucket, filename) -> bytes:
        try:
            r = self.conn.get_object(bucket, filename)
            return r.read()
        except Exception:
            self.__open__()
            time.sleep(1)
            logger.exception(f"Fail to get {bucket}/{filename}")
            raise Exception(f"Fail to get {bucket}/{filename}")

    @safe
    def get_bytes_stream(self, bucket, filename):
        return self.conn.get_object(bucket, filename)


    @future
    async def get_zip(self, filename) -> ResultE[bytes]:
        return await run_sync(
            self.get,
            settings.MINIO["data_source_bucket"],
            filename
        )

    def get_tar(self, filename) -> ResultE[bytes]:
        return self.get(settings.MINIO["data_source_bucket"], filename)

    def obj_exist(self, bucket, filename) -> bool:
        try:
            if not self.conn.bucket_exists(bucket):
                return False
            if self.conn.stat_object(bucket, filename):
                return True
            else:
                return False
        except S3Error as e:
            if e.code in ["NoSuchKey", "NoSuchBucket", "ResourceNotFound"]:
                return False
        except Exception:
            logger.exception(f"obj_exist {bucket}/{filename} got exception")
            return False
        return False

    def get_presigned_url(self, bucket, fnm, expires):
        for _ in range(10):
            try:
                return self.conn.get_presigned_url("GET", bucket, fnm, expires)
            except Exception:
                logger.exception(f"Fail to get_presigned {bucket}/{fnm}:")
                self.__open__()
                time.sleep(1)
        return


    async def download_file(self, bucket_name: str, object_name: str, file_path: str) -> ResultE[str]:
        """异步下载文件到本地"""
        try:
            # 使用线程池执行阻塞的IO操作
            await run_sync(
                self.conn.fget_object,
                bucket_name,
                object_name,
                file_path
            )
            logger.info(f"Successfully downloaded {object_name} to {file_path}")
            return Success(file_path)
        except S3Error as e:
            logger.error(f"Failed to download {object_name}: {e}")
            return Failure(Exception(f"S3Error: {e}"))
        except Exception as e:
            logger.error(f"Unexpected error downloading {object_name}: {e}")
            return Failure(Exception(f"Unexpected error: {e}"))

    async def remove_local_file(self, file_path: str) -> ResultE[bool]:
        """异步删除本地文件"""
        try:
            await run_sync( Path(file_path).unlink, True)
            logger.info(f"Successfully removed local file: {file_path}")
            return Success(True)
        except Exception as e:
            logger.error(f"Failed to remove local file {file_path}: {e}")
            return Failure(Exception(f"Failed to remove file: {e}"))

    async def remove_local_empty_dir(self, file_path: str) -> ResultE[bool]:
        """异步删除本地文件"""
        try:
            await run_sync( Path(file_path).rmdir)
            logger.info(f"Successfully removed local file: {file_path}")
            return Success(True)
        except Exception as e:
            logger.error(f"Failed to remove local file {file_path}: {e}")
            return Failure(Exception(f"Failed to remove file: {e}"))


    @future
    async def get_object_metadata(self, bucket_name: str, object_name: str) -> ResultE[dict[str, Any]]:
        """
        异步获取指定对象的元数据

        Args:
            bucket_name: 存储桶名称
            object_name: 对象名称

        Returns:
            ResultE[Dict]: 包含对象元数据的字典，如果失败则返回Failure
        """
        for attempt in range(3):
            try:
                # 使用线程池执行同步的stat_object操作
                metadata = await run_sync(
                    self.conn.stat_object,
                    bucket_name,
                    object_name
                )

                # 将元数据转换为字典格式
                metadata_dict = {
                    'bucket_name': metadata.bucket_name,
                    'object_name': metadata.object_name,
                    'size': metadata.size,
                    'etag': metadata.etag,
                    'last_modified': metadata.last_modified,
                    'content_type': metadata.content_type,
                    'metadata': dict(metadata.metadata) if metadata.metadata else {}
                }

                logger.info(f"Successfully retrieved metadata for {bucket_name}/{object_name}")
                return Success(metadata_dict)

            except S3Error as e:
                if e.code in ["NoSuchKey", "NoSuchBucket", "ResourceNotFound"]:
                    logger.warning(f"Object not found: {bucket_name}/{object_name}: {e}")
                    return Failure(Exception(f"Object not found: {e}"))
                else:
                    logger.error(f"S3Error retrieving metadata for {bucket_name}/{object_name}: {e}")
                    if attempt == 2:  # 最后一次尝试
                        return Failure(Exception(f"S3Error: {e}"))
            except Exception as e:
                logger.error(f"Unexpected error retrieving metadata for {bucket_name}/{object_name} (attempt {attempt + 1}): {e}")
                if attempt == 2:  # 最后一次尝试
                    return Failure(Exception(f"Unexpected error: {e}"))

            # 如果不是最后一次尝试，则重新连接并等待后重试
            if attempt < 2:
                await run_sync(self.__open__)
                await asyncio.sleep(1)

        return Failure(Exception(f"Failed to retrieve metadata for {bucket_name}/{object_name} after 3 attempts"))



class TempMinioFile:
    """异步上下文管理器，用于临时下载MINIO文件并在退出时自动清理"""

    def __init__(
        self,
        minio_bucket: MinioBucket,
        bucket_name: str,
        object_name: str,
        local_dir: Optional[str] = None,
        filename: Optional[str] = None,
        mode: str = 'r+b'  # 默认二进制读写模式
    ):
        self.minio_bucket = minio_bucket
        self.bucket_name = bucket_name
        self.object_name = object_name
        self.local_dir = local_dir
        if self.local_dir is None:
            self.temp_dir = tempfile.mkdtemp()
        self.filename = filename or Path(object_name).name
        self.mode = mode
        self.file_path: Optional[str] = None
        # self.file_handle: Optional[aiofiles.threadpool.binary.AsyncBufferedIOBase] = None
        self.file_handle: Optional[IO] = None

    async def __aenter__(self) -> ResultE[IO]:
        """进入上下文，下载文件并返回可读写的文件句柄"""
        # 确保目录存在
        await run_sync(lambda  ok:Path(self.local_dir or self.temp_dir).mkdir(exist_ok=ok), True)

        # 构建完整文件路径
        self.file_path = str((Path(self.local_dir or self.temp_dir) / self.filename).absolute())

        # 下载文件
        result = await self.minio_bucket.download_file(
            self.bucket_name,
            self.object_name,
            self.file_path
        )

        if isinstance(result, Failure):
            return result.alt(lambda err: Exception(f"Failed to download file: {err}"))

        # 以指定模式异步打开文件，返回文件句柄
        self.file_handle = open(self.file_path, self.mode)
        return Success(self.file_handle)

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """退出上下文，关闭文件句柄并删除本地文件"""
        # 首先关闭文件句柄
        if self.file_handle and not self.file_handle.closed:
            self.file_handle.close()

        # 然后删除临时文件
        if self.file_path and Path(self.file_path).exists():
            await self.minio_bucket.remove_local_file(self.file_path)
        if self.local_dir is None:
            await self.minio_bucket.remove_local_empty_dir(str(self.temp_dir))

        # 如果发生异常，记录但不阻止异常传播
        if exc_type:
            logger.warning(f"Exception in TempMinioFile context: {exc_type.__name__}: {exc_val}")

        return False  # 抑制异常



