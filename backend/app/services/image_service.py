import docker

from sqlalchemy.orm import Session
from .common_service import CommonService
from fastapi import Depends
from app.api.deps import get_db, MinioBucket, get_minio
from app.models.docker_models import DockerImage
from app.schemas.docker_models import DockerImageCreate, DockerImageUpdate 
from app.core.type_alias import ResultE, Success, Failure, safe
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
    ) -> ResultE[DockerImage]:
        return ResultE.do(
            DockerImage(
                image_id=images[0].id,
                tags=images[0].tags
            )
            for data in BUCKET.get_zip(file_path)
            for images in safe(self.docker_client.images.load)(data)
        )

    def load_tar(self, db: Session, file_path: str, tags: list[str], BUCKET: MinioBucket) -> ResultE[DockerImage]:
        return ResultE.do(
            docker_image
            for docker_image in self._load_tar_DooD_image(file_path, tags, BUCKET)
            for _ in self.create(db, docker_image).alt(lambda e: Exception(f"failed to load image: {file_path}{tags}"))
        )

    @safe
    def _get_image(self, id: str):
        return self.docker_client.images.get(id)

    def load_tar_from_local(self, db: Session, id: str) -> ResultE[DockerImage]:
        return ResultE.do(
            docker
            for image in self._get_image(id).alt(lambda err: Exception(f"no such {id} image: {err}"))
            for docker in self.create(db, DockerImage(image_id=str(image.id), tags=image.tags))
        )

image_service = ImageService()
