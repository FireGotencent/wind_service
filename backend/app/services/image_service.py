import docker

from .common_service import CommonService
from fastapi import Depends
from anyio.to_thread             import run_sync
from app.api.deps import get_db, MinioBucket, get_minio, AsyncSession
from app.models.docker_models import DockerImage
from app.schemas.docker_models import DockerImageCreate, DockerImageUpdate 
from app.core.type_alias import ResultE, Success, Failure, safe, asyncify, future, FutureResultE
from app.core.config import settings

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
            async for data in FutureResultE.from_typecast(BUCKET.get_zip(file_path))
            async for images in FutureResultE.from_result(safe(self.docker_client.images.load)(data))
        )

    def load_tar(self, db: AsyncSession, file_path: str, tags: list[str], BUCKET: MinioBucket) -> FutureResultE[DockerImage]:
        return FutureResultE.do(
            docker_image
            async for docker_image in self._load_tar_DooD_image(file_path, tags, BUCKET)
            async for _ in self.create(db, docker_image)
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

image_service = ImageService()
