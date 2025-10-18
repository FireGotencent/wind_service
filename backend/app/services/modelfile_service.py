import docker
import time
import anyio
import asyncio

from contextlib                  import contextmanager, asynccontextmanager
from .common_service             import CommonService
from .upload_service             import TarFile, file_service
from fastapi                     import Depends
from anyio.to_thread             import run_sync
from app.api.deps                import get_db, MinioBucket, get_minio, AsyncSession
from app.core.type_alias         import ResultE, Success, Failure, safe, future, FutureResultE, unwrap_result, Optional, is_successful, Any
from app.core.config             import settings
from app.core.minio              import TempMinioFile
from app.utils                   import logger
from app.models.modelfile_models import ModelFile, ModelFileComplete

class ModelFileService(CommonService[ModelFile, ModelFile, ModelFile]):
    """
    用户服务类，继承自 CommonService
    """

    def __init__(self):
        super().__init__(ModelFile)

    def get_recursive(self, db: AsyncSession, id: str) -> FutureResultE[ModelFileComplete]:
        return FutureResultE.do(
            ModelFileComplete(
                modelfile=modelfile,
                file=file,
            )
            async for modelfile in FutureResultE.from_typecast(self.get(db, id))
            async for file in FutureResultE.from_typecast(file_service.get(db, modelfile.model_file_id))
        )


modelfile_service = ModelFileService()
