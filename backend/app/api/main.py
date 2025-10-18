from fastapi import APIRouter

# from app.api.routes import items, login, private, users, utils
from app.api.routes import utils, train
from app.api.routes import image, task, llm, attack, modelfile, upload
from app.core.config import settings

api_router = APIRouter()
# api_router.include_router(login.router)
# api_router.include_router(users.router)
api_router.include_router(utils.router)
# api_router.include_router(items.router)
api_router.include_router(upload.router,    prefix="/dataset",      tags=["dataset"])
api_router.include_router(image.router,     prefix="/image",       tags=["image"])
api_router.include_router(task.router,      prefix="/task",        tags=["task"])
api_router.include_router(llm.router,       prefix="/llm_task",    tags=["llm_task"])
api_router.include_router(modelfile.router, prefix="/modelfile",   tags=["modelfile"])
api_router.include_router(attack.router,    prefix="/attack_task", tags=["attack_task"])
api_router.include_router(train.router,     prefix="/train",   tags=["train"])


# if settings.ENVIRONMENT == "local":
    # api_router.include_router(private.router)
