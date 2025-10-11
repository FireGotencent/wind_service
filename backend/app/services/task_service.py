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

    @future_safe
    async def consumer(self, awaitable, enqueue_callback=lambda : (), finish_callback=lambda : (), error_callback=lambda : ()):
        async with self.semaphore:
            logger.info(f"enqueueing another awaitbale")
            value = await awaitable
        # unwrap_result(finish_callback())
        return value

    @safe(exceptions=(Exception,))
    def docker_run(self, image: DockerImage, task: Task, options: dict[str, Any]):
        try:
            logger.info(f"{options = }")
            container = self.docker_client.containers.run(
                image=image.image_id,
                detach=True,
                name=task.name,
                remove=False,
                **options,
            )
            return container
        except Exception as e:
            logger.error(f"{e = }")
            raise e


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
            async for container in FutureResultE.from_result(image.bind(lambda image: self.docker_run(image, task, options)))
            async for _         in self.set_last_container_id(db, task, str(container.name))
            async for _         in self.set_task_status(db, task, TaskStatus.RUNNING)
        )

    def start_task(self, db: AsyncSession, task: Task, options: dict[str, Any]) -> FutureResultE[Container]:
        return self.pending_task(db, task, options)

    def stop_task(self, task: Task, timeout: int) -> ResultE[Task]:
        return self.docker_stop(task, timeout).map(lambda _: task)

    def set_task_status(self, db: AsyncSession, task: Task, status: TaskStatus):
        task.task_status = status
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def set_last_container_id(self, db, task: Task, container_id: str):
        task.container_id = container_id
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def get_container_by_id(self, id: str):
        task.container_id = container_id
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    @asynccontextmanager
    async def _build_run_arguments(
            self,
            BUCKET: MinioBucket,
            db: AsyncSession,
            task: Task,
            device_ids: Optional[list[str]] = None,
            volume_mappings: Optional[list[VolumeMapping]] = None
        ):
        """构建Docker运行参数"""
        run_args = {
        }

        task = Task(**task.model_dump())
        task.port_mappings=[PortMapping(**mapping) for mapping in task.port_mappings]
        task.volume_mappings=[VolumeMapping(**mapping) for mapping in task.volume_mappings]
        task.device_mappings=[DeviceMapping(**mapping) for mapping in task.device_mappings]

        # 端口映射
        if task.port_mappings:
            ports = {}
            for port in task.port_mappings:
                logger.info(f"{port = }")
                key = f"{port.container_port}/{port.protocol}"
                ports[key] = port.host_port
            run_args["ports"] = ports

            net = self.docker_client.networks.get("wind_service_backend")
            logger.info(f"{net = } {net.id = }")
            run_args["network"] = self.docker_client.networks.get("wind_service_backend").name

        # 环境变量
        if task.environment_variables:
            run_args["environment"] = task.environment_variables

        # if task.device_mappings:
            # devices = []
            # for device in task.device_mappings:
                # devices.append(
                    # f"{device.host_device}:{device.container_device}:{device.permissions}"
                # )
            # run_args["devices"] = devices

        # 资源限制
        if task.mem_limit:
            run_args["mem_limit"] = task.mem_limit

        # GPU支持
        # if task.gpu_enabled:
        if device_ids:
            # 使用指定的设备ID
            run_args["device_requests"] = [
                DeviceRequest(
                    driver="nvidia",
                    device_ids=device_ids,
                    capabilities=[["gpu"]]
                )
            ]
        else:
            run_args["device_requests"] = [
                DeviceRequest(
                    driver="nvidia",
                    device_ids=["-1"],
                    capabilities=[["gpu"]]
                )
            ]


        # 卷映射
        # if task.volume_mappings:
            # logger.info(f"{task.volume_mappings = }")
            # files: list[UploadedFile] = result_into_response(Fold.collect(
                # await asyncio.gather(*[
                    # FutureResultE.from_typecast(file_service.get(db, mapping.file_id)).awaitable()
                    # for mapping in task.volume_mappings
                # ]),
                # IOResultE.from_value(())
            # ))

            # contexts = [
                # TempMinioFile(
                    # BUCKET,
                    # settings.MINIO["data_source_bucket"],
                    # file.file_path,
                    # mode="rb+"
                # )
                # for file in files
            # ]
            # result_into_response(
                # Fold.collect(
                    # await asyncio.gather(*[ context.__aenter__() for context in contexts ]
                    # ),
                    # ResultE.from_value(())
                # )
            # )

            # run_args["volumes"] = {
                # con.name: vol.container_path
                # for con, vol in task.volume_mappings
            # }

        if volume_mappings:
            run_args["volumes"] = {
                mapping.local_path:  {
                    "bind": mapping.container_path,  # 容器内的挂载路径
                    "mode": "rw"                # 挂载模式：ro（只读）或 rw（读写）
                }
                for mapping in volume_mappings
            }

        if task.command:
            run_args["command"] = task.command
            # run_args["entrypoint"] = task.command[0]

        yield run_args

        if task.volume_mappings:
            result_into_response(
                Fold.collect(
                    await asyncio.gather(*[ context.__aexit__(None, None, None) for context in contexts ]
                    ),
                    ResultE.from_value(())
                )
            )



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

