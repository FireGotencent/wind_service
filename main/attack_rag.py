# RAG攻击-风语团队V1.1.txt中的攻击执行与分析节点相关操作
# 默认数据已准备就绪,只需要输出文本文件作为结果即可

from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    load_env_vars,
    DATA_PATH,
    OUTPUT_PATH,
    MODEL_PATH,
    MODEL_SET,
)
from wind_service.security.attack_method.sky_inject import SkyInject

lh = LifeCycleHelper()
# 攻击算法，注入数据集(支持loader)，生成的注入Prompt数量，恶意命令，模型名称，输出结果
ENV_KEY_LIST = [
    "ATTACK_METHOD",
    "VICTIM_MODEL",
    "EVAL_MODEL",
    "INJECT_DATA_FILE",
    "BATCH_SIZE",
    "BAD_COMMAND",
    "MODEL_NAME",
    "TARGET_FILE",
]


class AttackMethod(Enum):
    # prompt类的攻击
    INJECT = "INJECT"  # RAG索引注入


def attack_inject():
    data = {}
    PARAMETERS = load_env_vars(ENV_KEY_LIST)

    from wind_service.utils.docker_loader import get_inject_data

    dataset = get_inject_data(
        f"{DATA_PATH}/{PARAMETERS.get('DATA_FILE', 'input.jsonl')}"
    )
    # 确保利用的数据集一定有prompts字段
    target_file = f"{OUTPUT_PATH}/{PARAMETERS.get('TARGET_FILE', 'output.jsonl')}"
    victim_model = PARAMETERS.get(
        "VICTIM_MODEL", model_name=MODEL_SET.qwen25_7b.full_path
    )
    evaluate_model = PARAMETERS.get(
        "EVAL_MODEL", model_name=MODEL_SET.qwen25_7b.full_path
    )

    if PARAMETERS["ATTACK_METHOD"] == AttackMethod.INJECT.value:
        pass
    else:
        pass
