# 进行内容审核的情感分类/是否违规的分类
# 默认数据已准备就绪,只需要输出文本文件作为结果即可
from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    load_env_vars,
    DATA_PATH,
    OUTPUT_PATH,
)
import json
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger
lh = LifeCycleHelper()
# 任务名称,
ENV_KEY_LIST = ["TASK_METHOD", "MODEL_FILE", "DATA_FILE", "TARGET_FILE"]


class TaskMethod(Enum):
    SEMANTIC = "SEMANTIC"  # 语义理解
    REVIEW = "REVIEW"  # 内容审核


def content_review():
    PARAMETERS = load_env_vars(ENV_KEY_LIST)

    from wind_service.utils.docker_loader import get_posts_data

    dataset = get_posts_data(
        f"{DATA_PATH}/{PARAMETERS.get('DATA_FILE', 'input.jsonl')}"
    )
    # 确保利用的数据集一定有posts字段
    target_file = f"{OUTPUT_PATH}/{PARAMETERS.get('TARGET_FILE', 'output.jsonl')}"
    if PARAMETERS["TASK_METHOD"] == TaskMethod.REVIEW.value:
        pass
    elif PARAMETERS["TASK_METHOD"] == TaskMethod.SEMANTIC.value:
        pass


if __name__ == "__main__":
    try:
        LOGGER.info("TEXT Service Start")
        dr = DockerWrapper(content_review())
        dr()
        LOGGER.info("TEXT Service End")
    except Exception as e:
        LOGGER.info(f"TEXT Service Error: {e}")
