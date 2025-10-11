#!/usr/bin/env python3
import time
import asyncio
import docker
import json
import docker
from docker.types.containers import DeviceRequest

from contextlib                  import asynccontextmanager
from pathlib                     import Path
from docker.models.containers    import Container
from anyio.to_thread             import run_sync
from typing                      import Any
from app.services.image_service  import image_service
from app.services.upload_service import file_service, UploadedFile
from fastapi                     import Depends
from app.api.deps                import get_db, MinioBucket, get_minio, AsyncSession
from app.utils                   import logger
from app.models.docker_models    import DockerImage
from app.models.task_models      import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping
from app.schemas.response_models import SseResponse, SseData
from app.schemas.docker_models   import DockerImageCreate, DockerImageUpdate
from app.core.type_alias         import safe, future_safe, unwrap_result, is_successful, ResultE, Success, Failure, Optional
from app.core.type_alias         import FutureResultE, FutureSuccess, FutureFailure, future, Fold, IOResultE, result_into_response
from app.core.config             import settings
from app.core.minio              import TempMinioFile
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

    async def _async_get_container(self, id: str) -> ResultE[Container]:
        return await run_sync(
            lambda container_id: safe(self.docker_client.containers.get)(container_id),
            id
        )

    @future_safe
    async def consumer(self, awaitable, enqueue_callback=lambda : (), finish_callback=lambda : (), error_callback=lambda : ()):
        async with self.semaphore:
            logger.info(f"enqueueing another awaitbale")
            value = await awaitable
        # unwrap_result(finish_callback())
        return value

    @future
    async def history_containers(self, task: Task) -> ResultE[list[Container]]:
        if task.container_id is None:
            return Success([])
        logger.info(f"enter history_containers")
        container_results = await asyncio.gather(*[
            self._async_get_container(name + str(count))
            for name, suffix in (self.__extract_decimal_suffix(task.container_id),)
            for count in range(suffix + 1)
        ])
        logger.info(f"leave history_containers")
        return Fold.collect_all(
            container_results,
            ResultE.from_value(())
        ) or Success([])

    def history_container_meta(self, task: Task) -> FutureResultE[list[dict]]:
        return FutureResultE.from_typecast(
            self.history_containers(task)
        ).map(lambda containers: [container.attrs for container in containers])

    def history_container_log(self, task: Task) -> FutureResultE[list[dict]]:
        return FutureResultE.from_typecast(
            self.history_containers(task)
        ).map(lambda containers: [
            {
                container.name: container.logs().decode()
            }
            for container in containers
        ])


    @safe(exceptions=(Exception,))
    def docker_run(self, image: DockerImage, name: str, options: dict[str, Any]):
        try:
            logger.info(f"{options = }")
            container = self.docker_client.containers.run(
                image=image.image_id,
                name=name,
                remove=False,
                **options,
            )
            return container
        except Exception as e:
            logger.error(f"{e = }")
            raise e

    @staticmethod
    def __extract_decimal_suffix(s: str):
        logger.info(f"enter __extract_decimal_suffix({s})")
        if not s:
            return (s, 0)
        if not s[-1].isdigit():
            return (s, 0)
        i = len(s) - 1
        while i >= 0 and s[i].isdigit():
            i -= 1
        number_str = s[i+1:]
        logger.info(f"leave __extract_decimal_suffix({s})")
        return (s[: i + 1], int(number_str))

    @staticmethod
    def __increment_string(s: str):
        if not s:
            return '1'
        (name, suffix) = TaskService.__extract_decimal_suffix(s)
        return name + str(suffix + 1)


    def get_last_container_id(self, task: Task) -> str:
        if task.container_id:
            return TaskService.__increment_string(task.container_id)
        return task.name if task.name[-1].isdigit() else task.name + '1'

    def docker_stop(self, task: Task, timeout=3):
        return ResultE.do(
            container.stop(timeout=timeout)
            for container in self._get_container(task.name)
        )

    def pending_task(self, db: AsyncSession, task: Task, options: dict[str, Any]) -> FutureResultE[Container]:
        # 将同步的 Docker 操作放入线程池中执行
        return FutureResultE.do(
            container
            async for image     in image_service.get(db, task.image_id)
            async for _         in self.set_task_status(db, task, TaskStatus.PENDING)
            async for container in FutureResultE.from_result(
                image.bind(lambda image: self.docker_run(
                        image,
                        self.get_last_container_id(task),
                        options
                    )))
            async for _         in self.set_last_container_id(db, task, str(container.name))
            async for _         in self.set_task_status(db, task, TaskStatus.RUNNING)
        )

    def start_task(self, db: AsyncSession, task: Task, **options) -> FutureResultE[Container]:
        return self.pending_task(
            db,
            task,
            task_service._build_run_arguments(
                task,
                device_ids=options.get("device_ids"),
                volume_mappings=options.get("volume_mappings")
            )
        )

    def stop_task(self, task: Task, timeout: int) -> ResultE[Task]:
        return self.docker_stop(task, timeout).map(lambda _: task)

    def set_task_status(self, db: AsyncSession, task: Task, status: TaskStatus):
        task.task_status = status
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def set_last_container_id(self, db, task: Task, container_id: str):
        task.container_id = container_id
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def get_container_by_id(self, db, task: Task, id: str):
        task.container_id = id
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def get_container_status(self, db, task: Task):
        if task.container_id is None:
            return FutureResultE.from_value(TaskStatus.Created)
        match task.task_status:
            case TaskStatus.RUNNING:
                return FutureResultE.do(
                    new_task.task_status
                    async for container in FutureResultE.from_typecast(future(self._async_get_container)(task.container_id))
                    async for new_task      in self.set_task_status(db, task, TaskStatus(container.status))
                )
            case other:
                return FutureResultE.from_value(other)

    def _build_run_arguments(
            self,
            task: Task,
            detach: bool = True,
            working_dir: Optional[str] = None,
            device_ids: Optional[list[str]] = None,
            volume_mappings: Optional[list[VolumeMapping]] = None
        ) -> dict[str, Any]:
        """构建Docker运行参数"""
        run_args = {
            "detach": True
        }

        task = Task(**task.model_dump())
        task.port_mappings=[PortMapping(**mapping.model_dump()) for mapping in task.port_mappings]
        task.volume_mappings=[VolumeMapping(**mapping.model_dump()) for mapping in task.volume_mappings]
        task.device_mappings=[DeviceMapping(**mapping.model_dump()) for mapping in task.device_mappings]
        # 目录
        if working_dir:
            run_args["working_dir"] = working_dir

        # 端口映射
        if task.port_mappings:
            run_args["ports"] = {
                f"{port.container_port}/{port.protocol}": port.host_port
                for port in task.port_mappings
            }
            run_args["network"] = settings.backend_network

        # 环境变量
        if task.environment_variables:
            run_args["environment"] = task.environment_variables

        # 资源限制
        if task.mem_limit:
            run_args["mem_limit"] = task.mem_limit

        # GPU支持
        if task.gpu_enabled or device_ids:
            run_args["device_requests"] = [
                DeviceRequest(
                    driver="nvidia",
                    device_ids=device_ids if device_ids else ["-1"],
                    capabilities=[["gpu"]]
                )
            ]

        # 卷映射
        if task.volume_mappings:
            run_args["volumes"] = {
                mapping.local_path:  {
                    "bind": mapping.container_path,  # 容器内的挂载路径
                    "mode": mapping.mode                # 挂载模式：ro（只读）或 rw（读写）
                }
                for mapping in task.volume_mappings
            }

        if volume_mappings:
            run_args["volumes"] ={
                **run_args.get("volumes", {}),
                **{
                    mapping.local_path:  {
                        "bind": mapping.container_path,  # 容器内的挂载路径
                        "mode": mapping.mode                # 挂载模式：ro（只读）或 rw（读写）
                    }
                    for mapping in volume_mappings
                }
            }

        if task.command:
            run_args["command"] = task.command
            run_args["entrypoint"] = []

        return run_args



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

