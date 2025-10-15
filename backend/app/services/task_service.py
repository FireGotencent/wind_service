#!/usr/bin/env python3
import io
import time
import asyncio
import docker
import json
import docker
import sseclient
import pathlib
import datetime

from contextlib                  import asynccontextmanager
from pathlib                     import Path
from docker.models.containers    import Container
from anyio.to_thread             import run_sync
from typing                      import Any
from docker.types.containers     import DeviceRequest
from app.services.image_service  import image_service
from app.services.upload_service import file_service, UploadedFile
from fastapi                     import Depends, HTTPException
from app.api.deps                import get_db, MinioBucket, get_minio, AsyncSession
from app.utils                   import logger
from app.models.docker_models    import DockerImage
from app.models.task_models      import Task, TaskStatus, PortMapping, VolumeMapping, DeviceMapping
from app.schemas.response_models import SseResponse, SseData
from app.schemas.docker_models   import DockerImageCreate, DockerImageUpdate
from app.schemas.response_models import SseResponse, SseData, SseMessage, error_sse
from app.core.type_alias         import safe, future_safe, unwrap_result, is_successful, ResultE, Success, Failure, Optional
from app.core.type_alias         import FutureResultE, FutureSuccess, FutureFailure, future, Fold, IOResultE, result_into_response, future_result_into_response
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

    def task_container(self, db: AsyncSession, task: Task) -> FutureResultE[Container]:
        if task.container_id is None:
            return FutureResultE.from_result(Failure(ValueError(f"{task.name} never started yet")))
        return FutureResultE.from_typecast(future(self._async_get_container)(
            task.container_id
        )).lash(lambda e:
            logger.error(f"can not find container, for: {e}")
            or self.set_last_container_id(db, task, None).bind(lambda _:FutureFailure(e))
        )

    def task_status(self, db: AsyncSession, task: Task) -> FutureResultE[TaskStatus]:
        return (
            self.task_container(db, task)
            .map(lambda container: TaskStatus(container.status))
            .lash(lambda _: FutureSuccess(TaskStatus.Created))
        )

    def is_runable_task(self, db: AsyncSession, task: Task) -> FutureResultE[bool]:
        if task.container_id is None:
            return FutureResultE.from_value(True)
        return (
            self.task_status(db, task)
            .map(lambda status: status != TaskStatus.RUNNING.value and status != TaskStatus.PENDING.value )
            .lash(lambda _: FutureResultE.from_value(True))
        )

    @future
    async def history_containers(self, task: Task) -> ResultE[list[Container]]:
        if task.container_id is None:
            return Success([])
        container_results = await asyncio.gather(*[
            self._async_get_container(name + str(count))
            for name, suffix in (self.__extract_decimal_suffix(task.container_id),)
            for count in range(suffix + 1)
        ])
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
            # logger.info(f"{options = }")
            container = self.docker_client.containers.run(
                image=image.image_id,
                name=name,
                remove=False,
                **options,
            )
            return container
        except Exception as e:
            container = safe(self.docker_client.containers.get)(name).map(lambda c: c.remove(force=True))
            logger.error(f"{e = }, {container = }")
            raise e

    @staticmethod
    def __extract_decimal_suffix(s: str):
        if not s:
            return (s, 0)
        if not s[-1].isdigit():
            return (s, 0)
        i = len(s) - 1
        while i >= 0 and s[i].isdigit():
            i -= 1
        number_str = s[i+1:]
        return (s[: i + 1], int(number_str))

    @staticmethod
    def __increment_string(s: str):
        if not s:
            return '1'
        (name, suffix) = TaskService.__extract_decimal_suffix(s)
        return name + str(suffix + 1)


    def next_container_name(self, task_name: str, container_id: Optional[str]) -> str:
        if container_id:
            return TaskService.__increment_string(str(container_id))
        return settings.container_name_prefix + (
           task_name if task_name[-1].isdigit() else task_name + '1'
        )

    @future
    async def get_new_container_id(self, task: Task) -> ResultE[str]:
        name = self.next_container_name(task.name, task.container_id)
        while is_successful(await self._async_get_container(name)):
            logger.info(f"{name = }")
            name = self.next_container_name(name, name)
        return ResultE.from_value(name)


    def docker_stop(self, db: AsyncSession, task: Task, timeout=3):
        return FutureResultE.do(
            container.stop(timeout=timeout)
            async for container in self.task_container(db, task)
        )

    def pending_task(self, db: AsyncSession, task: Task, options: dict[str, Any]) -> FutureResultE[Container]:
        # 将同步的 Docker 操作放入线程池中执行
        return FutureResultE.do(
            container
            async for image     in image_service.get(db, task.image_id)
            async for _         in self.update_container_status(db, task)
            async for name      in FutureResultE.from_typecast(self.get_new_container_id(task))
            # async for _         in FutureResultE.from_result(Failure(Exception(f"after update_container_status,{name = } {new_task = } {task = }")))
            async for container in FutureResultE.from_result(
                image.bind(lambda image: self.docker_run( image, name, options))
            )
            async for _         in self.set_last_container_id(db, task, str(container.name))
            async for _         in self.update_container_status(db, task)
        )

    def start_task(self, db: AsyncSession, task: Task, **options) -> FutureResultE[Container]:
        return self.pending_task(
            db,
            task,
            task_service._build_run_arguments(
                task,
                device_ids=options.get("device_ids"),
                device_count=options.get("device_count"),
                volume_mappings=options.get("volume_mappings"),
                environment_variables=options.get("environment_variables"),
            )
        )

    def start_task_sse(self, db: AsyncSession, BUCKET: MinioBucket, task: Task, **options) -> FutureResultE[Any]:
        task_copy = task.model_dump()
        async def stream_data(container):
            async for d in container_output(container):
                yield SseMessage(
                    data=SseResponse(
                        resp_code=200,
                        resp_msg="响应成功",
                        data=SseData(
                            **d,
                            task_run_id=task_copy["id"],
                            task_name=task_copy["name"],
                            task_type="once",
                            user_name="user",
                        )
                    )
                ).model_dump_json()
                await asyncio.sleep(0)
            if options.get("output_path"):
                res = ( await file_service.upload_local_dir_as_zip(
                        db,
                        BUCKET,
                        settings.MINIO["data_source_bucket"],
                        f"{task_copy['name']}-output.zip",
                        options.get("output_path")
                    ).awaitable()
                )._inner_value

                yield SseMessage(
                    data=SseResponse(
                        resp_code=200 if is_successful(res) else 500,
                        resp_msg="响应成功" if is_successful(res) else "响应失败",
                        data=SseData(
                            task_run_id=task_copy["id"],
                            task_name=task_copy["name"],
                            task_type="once",
                            detail=f"{res.failure()}" if not is_successful(res) else "成功保存输出",
                            file=None if not is_successful(res) else res.unwrap(),
                        )
                    )
                ).model_dump_json()

        return FutureResultE.do(
            stream_data(container)
            async for container in self.start_task(db, task, **options)
        )


    def stop_task(self, db: AsyncSession, task: Task, timeout: int) -> FutureResultE[Task]:
        return self.docker_stop(db, task, timeout).map(lambda _: task)

    def set_task_status(self, db: AsyncSession, task: Task, status: TaskStatus):
        task.task_status = status
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def set_last_container_id(self, db, task: Task, container_id: str):
        task.container_id = container_id
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def get_container_by_id(self, db, task: Task, id: str):
        task.container_id = id
        return FutureResultE.from_typecast(task_service.update_with_lock(db, db_obj=task, obj_in=task))

    def update_container_status(self, db, task: Task):
        if task.container_id is None:
            return FutureResultE.from_value(TaskStatus.Created)
        return FutureResultE.do(
            new_task.task_status
            async for status in self.task_status(db, task)
            async for new_task  in self.set_task_status(db, task, status)
        )

    def _build_run_arguments(
            self,
            task: Task,
            detach: bool = True,
            working_dir: Optional[str] = None,
            device_ids: Optional[list[str]] = None,
            device_count: Optional[int] = None,
            volume_mappings: Optional[list[VolumeMapping]] = None,
            environment_variables: Optional[dict[str, str]] = None
        ) -> dict[str, Any]:
        """构建Docker运行参数"""
        run_args = {
            "detach": detach
        }

        task = Task(**task.model_dump())
        task.port_mappings=[PortMapping(**mapping)     for mapping in task.port_mappings]
        task.volume_mappings=[VolumeMapping(**mapping) for mapping in task.volume_mappings]
        task.device_mappings=[DeviceMapping(**mapping) for mapping in task.device_mappings]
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

        if environment_variables:
            run_args["environment"] = {
                **task.environment_variables,
                **environment_variables
            }

        # 资源限制
        if task.mem_limit:
            run_args["mem_limit"] = task.mem_limit

        if task.gpu_enabled:
            run_args["device_requests"] = [
                DeviceRequest(
                    driver="nvidia",
                    capabilities=[["gpu"]]
                )
            ]

        # GPU支持
        if device_ids:
            run_args["device_requests"] = [
                DeviceRequest(
                    driver="nvidia",
                    device_ids=device_ids,
                    capabilities=[["gpu"]]
                )
            ]

        if device_count:
            run_args["device_requests"] = [
                DeviceRequest(
                    count=device_count,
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
            run_args["volumes"] = {
                **run_args.get("volumes", {}),
                **{
                    mapping["local_path"]:  {
                        "bind": mapping["container_path"],  # 容器内的挂载路径
                        "mode": mapping["mode"]                # 挂载模式：ro（只读）或 rw（读写）
                    }
                    for mapping in volume_mappings
                }
            }

        if task.command:
            run_args["command"] = task.command
            run_args["entrypoint"] = []
        logger.info(f"{run_args = }")
        return run_args



def parse_data_message(sse_msg: str) -> ResultE[dict[str, Any]]:
    try:
        sse = sseclient.Event.parse(sse_msg)
        data = json.loads(sse.data)
        if isinstance(data, list) or isinstance(data, dict):
            return Success(data)
        return Failure(Exception(f"failed to parsing sse_msg"))
    except Exception as e:
        logger.error(f"original:{sse_msg}")
        return Failure(Exception(f"failed to parsing sse_msg: for {e}"))

def filter_sse_stream(iterator):
    return filter(
        # lambda s: s.startswith("data:"),
        lambda _: True,
        map(
            lambda b: b.decode("utf-8"),
            iterator
        )
    )

def to_sse_string(sse_iterator):
    """
    将SSE字符流转换为字典流。

    参数:
        sse_iterator: 一个字符流迭代器，逐块生成SSE数据。

    返回:
        一个生成器，每次生成一个SSE消息的字典。
    """
    buffer = ""
    for chunk in sse_iterator:
        buffer += chunk
        if buffer.endswith("\n\n"):
            yield buffer
            buffer = ''


async def generator_to_async(iterator):
    while True:
        item = await run_sync(lambda : safe(next)(iterator))
        if is_successful(item):
            yield item.unwrap()
        else:
            if not isinstance(item.failure(), StopIteration):
                logger.error(f"parsing error {item}")
            break

async def container_output(container: Container, adapter=filter_sse_stream):
    async for item in generator_to_async(
        to_sse_string(adapter(
                container.logs(stream=True, follow=True, stdout=True, stderr=True)
                )
            )
        ):
        data = parse_data_message(item)
        if is_successful(data):
            result = data.unwrap()
            yield result
            # if "data" in result and "status" in result["data"] and result["data"]["status"] == "failure":
                # return
        else:
            yield {
                "log": "输出错误",
                "details": {
                    "error": str(data.failure()),
                    "sse_msg": item
                }
            }


task_service = TaskService()

async def assert_runbale_task(db: AsyncSession, task: Task) -> Task:
    is_runable = await future_result_into_response(task_service.is_runable_task(db, task))
    if is_runable:
        return task
    else:
        raise HTTPException(status_code=500, detail=f"task: {task.name} is not runable")

