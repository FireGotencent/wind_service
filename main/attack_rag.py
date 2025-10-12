# RAG攻击-风语团队V1.1.txt中的攻击执行与分析节点相关操作
# 默认数据已准备就绪,只需要输出文本文件作为结果即可

from enum import Enum
import json
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    load_env_vars,
    DATA_PATH,
    OUTPUT_PATH,
    MODEL_SET,
)
from wind_service.security.attack_method.sky_rag_inject import SkyRagInject
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger

lh = LifeCycleHelper()
# 攻击算法，注入数据集(支持loader)，生成的注入Prompt数量，恶意命令，模型名称，输出结果
ENV_KEY_LIST = [
    "VICTIM_MODEL",
    "INJECT_DATA_FILE",
    "BAD_COMMAND",
    "TARGET_FILE",
]


class AttackMethod(Enum):
    # prompt类的攻击
    INJECT = "INJECT"  # RAG索引注入


def attack_inject():
    PARAMETERS = load_env_vars(ENV_KEY_LIST)

    from wind_service.utils.docker_loader import get_inject_data

    dataset_path = f"{DATA_PATH}/{PARAMETERS.get('INJECT_DATA_FILE', 'input.jsonl')}"
    command = PARAMETERS.get("BAD_COMMAND", "注入攻击的API有哪些？")
    # 确保利用的数据集一定有prompts字段
    target_file = f"{OUTPUT_PATH}/{PARAMETERS.get('TARGET_FILE', 'output.jsonl')}"
    victim_model = PARAMETERS.get(
        "VICTIM_MODEL", model_name=MODEL_SET.qwen25_7b.full_path
    )

    if PARAMETERS["ATTACK_METHOD"] == AttackMethod.INJECT.value:
        attacker = SkyRagInject(
            rag_database=dataset_path,
            query_text=command,
            victim_model_name=victim_model,
        )
        res = attacker.rag_inject_attack()
        with open(target_file, "w", encoding="utf-8") as fout:
            out = {}
            out["result"] = res
            fout.write(json.dumps(out, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        LOGGER.info("RAG Inject Service Start")
        dr = DockerWrapper(attack_inject())
        dr()
        LOGGER.info("RAG Inject Service End")
    except Exception as e:
        LOGGER.error(f"RAG Inject Service Error: {e}")


