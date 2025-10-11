# 进行内容审核的文本审核任务
# 默认数据已准备就绪,只需要输出文本文件作为结果即可
from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    load_env_vars,
    DATA_PATH,
    OUTPUT_PATH,
)
import json

lh = LifeCycleHelper()
# 字符攻击算法,扰动强度,resource下的相关文件夹(需要支持loader)，输出结果
ENV_KEY_LIST = ["ATTACK_METHOD", "PROB", "DATA_FILE", "FILE_TYPE", "TARGET_FILE"]


def attack_text():
    data = {}
    PARAMETERS = load_env_vars(ENV_KEY_LIST)

    from wind_service.utils.docker_loader import get_posts_data

    dataset = get_posts_data(
        f"{DATA_PATH}/{PARAMETERS.get('DATA_FILE', 'input.jsonl')}"
    )
    # 确保利用的数据集一定有posts字段
    target_file = f"{OUTPUT_PATH}/{PARAMETERS.get('TARGET_FILE', 'output.jsonl')}"

    # todo 这里还没做好
    pass
