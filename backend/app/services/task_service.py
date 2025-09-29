#!/usr/bin/env python3
import asyncio
import docker
import json
import docker

from docker.models.containers    import Container
from anyio.to_thread             import run_sync
from typing                      import Any
from app.services.image_service  import image_service
from fastapi                     import Depends
from app.api.deps                import get_db, MinioBucket, get_minio, AsyncSession
from app.utils                   import logger
from app.models.docker_models    import DockerImage
from app.models.task_models      import Task, TaskStatus
from app.schemas.response_models import SseResponse, SseData
from app.schemas.docker_models   import DockerImageCreate, DockerImageUpdate
from app.core.type_alias         import safe, future_safe, unwrap_result, is_successful, ResultE, Success, Failure
from app.core.type_alias         import FutureResultE, FutureSuccess, FutureFailure
from app.core.config             import settings
from .common_service             import CommonService


class TaskService(CommonService[Task, Task, Task]):
    def __init__(self, queue_size=1024):
        super().__init__(Task)
        self.docker_client = docker.client.DockerClient(base_url='unix://var/run/docker.sock')
        self.semaphore = asyncio.Semaphore(queue_size)

    def set_status(self, db, task: Task, status: TaskStatus):
        task.task_status = status
        logger.info(f"{id(task) = }, {task = }")
        return FutureResultE.do(
            update
            async for update in FutureResultE.from_future(self.update(
                db,
                db_obj=task,
                obj_in=task
            ))
        )

    @safe
    def _get_container(self, id: str):
        return self.docker_client.containers.get(id)

    @future_safe
    async def consumer(self, awaitable, enqueue_callback=lambda : (), finish_callback=lambda : (), error_callback=lambda : ()):
        async with self.semaphore:
            logger.info(f"enqueueing another awaitbale")
            value = await awaitable
        # unwrap_result(finish_callback())
        return value

    @safe(exceptions=(Exception,))
    def docker_run(self, image: DockerImage, task: Task):
        return self.docker_client.containers.run(
            image=image.image_id,
            detach=True,
            name=task.name,
            remove=True
        )

    def docker_stop(self, task: Task, timeout=3):
        return ResultE.do(
            container.stop(timeout=timeout)
            for container in self._get_container(task.name)
        )

    def pending_task(self, db: AsyncSession, task: Task) -> FutureResultE[Container]:
        # 将同步的 Docker 操作放入线程池中执行
        return FutureResultE.do(
            container
            async for image     in image_service.get(db, task.image_id)
            async for _         in self.set_task_status(db, task, TaskStatus.PENDING)
            async for container in FutureResultE.from_result(image.bind(lambda image: self.docker_run(image, task)))
            async for _         in self.set_last_container_id(db, task, str(container.id))
            async for _         in self.set_task_status(db, task, TaskStatus.RUNNING)
        )
        # logger.info(f"容器启动成功！容器 ID: {container_coro.id}")

    def start_task(self, db: AsyncSession, task: Task) -> FutureResultE[Container]:
        return self.pending_task(db, task)
        # initial_task =  task_service.pending_task(db, task)
        # if not is_successful(initial_task):
            # return Failure(Exception(initial_task.failure()))
        # else:
            # container = initial_task.unwrap()
            # return Success(container)

    def stop_task(self, task: Task, timeout: int) -> ResultE[Task]:
        return self.docker_stop(task, timeout).map(lambda _: task)

    def set_task_status(self, db: AsyncSession, task: Task, status: TaskStatus):
        task.task_status = status
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def set_last_container_id(self, db, task: Task, container_id: str):
        task.container_id = container_id
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))


def parse_data_message(sse_msg: str) -> ResultE[dict[str, Any]]:
    json_str = sse_msg[5:].strip(" \n").replace("\n", r'\\n')
    try:
        if sse_msg.startswith("data:"):
            return Success(json.loads(json_str))
        else:
            logger.error(f"original:{json_str}")
            return Failure(Exception(f"failed to parsing sse_msg"))
    except Exception as e:
        logger.error(f"original:{json_str}")
        return Failure(Exception(f"failed to parsing sse_msg: for {e}"))

def filter_sse_stream(iterator):
    return filter(
        # lambda s: s.startswith("data:"),
        lambda s: True,
        map(
            lambda b: b.decode("utf-8"),
            iterator
        )
    )

async def generator_to_async(iterator):
    while True:
        item = await run_sync(lambda : safe(next)(iterator))
        if is_successful(item):
            yield item.unwrap()
        else:
            break

async def container_output(container, adapter=filter_sse_stream):
    async for item in generator_to_async(
        adapter(
            container.logs(stream=True, stderr=True, stdout=True)
            )
        ):
        data = parse_data_message(item)
        if is_successful(data):
            result = data.unwrap()
            yield result
            if "data" in result and "status" in result["data"] and result["data"]["status"] == "failure":
                return
        else:
            yield {
                "log": "输出错误",
                "details": {
                    "error": str(data.failure()),
                    "sse_msg": item
                }
            }


task_service = TaskService()

