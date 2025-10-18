import docker
import time
import anyio
import asyncio

from contextlib import contextmanager, asynccontextmanager
from .common_service import CommonService
from .upload_service import TarFile, UploadedFile
from fastapi import Depends
from anyio.to_thread             import run_sync
from app.api.deps import get_db, MinioBucket, get_minio, AsyncSession
from app.models.docker_models import DockerImage
from app.schemas.docker_models import DockerImageCreate, DockerImageUpdate
from app.core.type_alias import ResultE, Success, Failure, safe, future, FutureResultE, unwrap_result, Optional, is_successful, Any
from app.core.config import settings
from app.core.minio import TempMinioFile
from app.utils import logger

class ImageService(CommonService[DockerImage, DockerImage, DockerImage]):
    """
    用户服务类，继承自 CommonService
    """

    def __init__(self):
        super().__init__(DockerImage)
        self.docker_client = docker.client.DockerClient(base_url='unix://var/run/docker.sock')


    def _load_tar_DooD_image(self,
        file_path: str,
        tags: list[str],
        BUCKET: MinioBucket,
    ) -> FutureResultE[DockerImage]:
        return FutureResultE.do(
            DockerImage(
                image_id=str(images[0].id),
                tags=images[0].tags
            )
            async for data in FutureResultE.from_typecast(BUCKET.get_bytes(file_path))
            async for images in FutureResultE.from_result(safe(self.docker_client.images.load)(data))
        )

    def load_tar(self, db: AsyncSession, file_path: str, tags: list[str], BUCKET: MinioBucket):
        return FutureResultE.do(
            docker_image
            async for docker_image in self._load_tar_DooD_image(file_path, tags, BUCKET)
            async for _ in FutureResultE.from_typecast(self.create(db, docker_image))
        ).alt(lambda e: Exception(f"failed to load image {file_path}{tags}: {e}"))

    @safe
    def _get_image(self, id: str):
        return self.docker_client.images.get(id)

    def load_tar_from_local(self, db: AsyncSession, id: str) -> FutureResultE[DockerImage]:
        return FutureResultE.do(
            docker
            async for image in FutureResultE.from_result(self._get_image(id).alt(lambda err: Exception(f"no such {id} image: {err}")))
            async for docker in FutureResultE.from_typecast(self.create(db, DockerImage(image_id=str(image.id), tags=image.tags)))
        )

    def new_container(self, image_id: str, tag: Optional[str]):
        return self.docker_client.containers.run(
            image_id,
            entrypoint="sleep",
            command=[str(settings.image_fs_timeout)],
            name=f'image_fs_{"_".join(tag.split(":"))}' if tag else None,
            detach=True,
            remove=True,
            ports=None,
        )

    @future
    async def update_image_sha_id(self, db: AsyncSession, image: DockerImage, sha_id: str) -> ResultE[DockerImage]:
        image.image_id = sha_id
        return (await self.update(db, db_obj=image, obj_in=image))._inner_value

    async def open_container(self, image_id: str, tag: Optional[str], update_func):
        async def commit_and_make_container(container):
            if tag:
                repo, _tag = tag.split(":")
                image = container.commit(repo, _tag)
                a = (await update_func(image.id))._inner_value
                logger.info(f"{a = }")
            return self.new_container(image_id, tag)

        container_res = safe(self.docker_client.containers.get)(f'image_fs_{"_".join(tag.split(":"))}' if tag else None)
        if is_successful(container_res):
            container = container_res.unwrap()
            if container.status != 'running':
                container = await commit_and_make_container(container)
        else:
            container = self.new_container(image_id, tag)
        return Success(container)

    @asynccontextmanager
    async def open_image_as_container(
        self,
        db: AsyncSession,
        image_id: str,
        flush: bool
    ):
        docker_image = unwrap_result((await self.get(db, image_id))._inner_value)
        container = unwrap_result(
            await self.open_container(
                docker_image.image_id,
                tag=docker_image.tags[-1] if (docker_image.tags) else None,
                update_func=lambda sha_id: self.update_image_sha_id(db, image, sha_id)
            )
        )
        yield container
        if flush:
            repo, tag = docker_image.tags[-1].split(":") if docker_image.tags else (None, None)
            image = container.commit(repo, tag)
            docker_image.image_id = image.id
            unwrap_result((await self.update(db, db_obj=docker_image, obj_in=docker_image))._inner_value)

    async def copy_to_container(self, container, path: str, data) -> ResultE[bool]:
        try:
            return Success(await run_sync(container.put_archive, path, data))
        except docker.errors.APIError as e:
            return Failure(Exception(f"failed to copy file to container: {e.explanation if hasattr(e, 'explanation') else e}"))
        except Exception as e:
            return Failure(Exception(f"failed to copy file to container: {e}"))

    async def copy_to_local_as_stream(self, container, path: str):
        try:
            return Success((await run_sync(container.get_archive, path))[0])
        except docker.errors.APIError as e:
            return Failure(Exception(f"failed to copy file to local: {e.explanation if hasattr(e, 'explanation') else e}"))
        except Exception as e:
            return Failure(Exception(f"failed to copy file to local: {e}"))

    @future
    async def put_tar(self, db: AsyncSession, path: str, image: DockerImage, BUCKET: MinioBucket, file: UploadedFile) -> ResultE[Any]:
        try:
            async with TempMinioFile(
                BUCKET,
                file.type.get_bucket_name(),
                file.file_path,
                mode="rb+"
            ) as file_handle:
                if not is_successful(file_handle):
                    logger.error(Exception(f"Failed to download file: {file_handle.failure()}"))
                    return file_handle
                handle = file_handle.unwrap()

                async with self.open_image_as_container(db, image.id, flush=False) as container:
                    return await self.copy_to_container(container, path, handle)
        except Exception as e:
            return Failure(Exception(f"failed to put file {file.file_path}:  {e}"))

    @future
    async def get_from_image(self, db: AsyncSession, path: str, image: DockerImage) -> ResultE[Any]:
        try:
            async with self.open_image_as_container(db, image.id, flush=False) as container:
                return await self.copy_to_local_as_stream(container, path)
        except Exception as e:
            return Failure(Exception(f"failed to get file {path}:  {e}"))

image_service = ImageService()
