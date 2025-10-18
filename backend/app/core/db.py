from sqlmodel import Session, create_engine, select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app import crud
from app.core.config import settings
# from app.models import User, UserCreate
from app.models.upload_models import UploadedFile
from app.models.docker_models import DockerImage
from app.models.task_models import Task
from app.models.modelfile_models import ModelFile
import logging
logging.basicConfig(level=logging.INFO)

engine = create_engine(str(settings.SQLALCHEMY_DATABASE_URI))
async_engine = create_async_engine(
    str(settings.SQLALCHEMY_DATABASE_URI),
    # echo=DataBaseConfig.db_echo,
    # max_overflow=DataBaseConfig.db_max_overflow,
    # pool_size=DataBaseConfig.db_pool_size,
    # pool_recycle=DataBaseConfig.db_pool_recycle,
    # pool_timeout=DataBaseConfig.db_pool_timeout,
)

AsyncSessionLocal = async_sessionmaker(autocommit=False, autoflush=True, bind=async_engine)

# make sure all SQLModel models are imported (app.models) before initializing DB
# otherwise, SQLModel might fail to initialize relationships properly
# for more details: https://github.com/fastapi/full-stack-fastapi-template/issues/28


def init_db(session: Session) -> None:
    # Tables should be created with Alembic migrations
    # But if you don't want to use migrations, create
    # the tables un-commenting the next lines
    from sqlmodel import SQLModel

    # This works because the models are already imported and registered from app.models
    logging.info(f"{SQLModel.metadata.create_all(engine) = }")
    logging.info(f"{SQLModel.metadata.tables = }")
    for table in SQLModel.metadata.tables:
        logging.info(table)

    # user = session.exec(
        # select(User).where(User.email == settings.FIRST_SUPERUSER)
    # ).first()
    # if not user:
        # user_in = UserCreate(
            # email=settings.FIRST_SUPERUSER,
            # password=settings.FIRST_SUPERUSER_PASSWORD,
            # is_superuser=True,
        # )
        # user = crud.create_user(session=session, user_create=user_in)
