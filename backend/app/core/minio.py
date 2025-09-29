import time

from contextlib import asynccontextmanager
from anyio.to_thread import run_sync
from minio import Minio
from minio.error import S3Error
from io import BytesIO
from app.core.config import settings
from app.core.type_alias import ResultE, safe, Success, Failure, future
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
            self.conn = Minio(settings.MINIO["host"],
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

    def get_presigned_url(self, bucket, fnm, expires):
        for _ in range(10):
            try:
                return self.conn.get_presigned_url("GET", bucket, fnm, expires)
            except Exception:
                logger.exception(f"Fail to get_presigned {bucket}/{fnm}:")
                self.__open__()
                time.sleep(1)
        return


    # @asynccontextmanager
    # async def temporary_open(self, bucket, filename, temp_dir='/tmp'):
