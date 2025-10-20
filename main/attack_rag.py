# RAG攻击-风语团队V1.1.txt中的攻击执行与分析节点相关操作
# 默认数据已准备就绪,只需要输出文本文件作为结果即可

from enum import Enum
import json
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    DATA_PATH,
    OUTPUT_PATH,
    MODEL_SET,
    DIR_SET,
    DATA_SET,
)
import os
from wind_service.security.attack_method.sky_rag_inject import SkyRagInject
from wind_service.wind_logs.logger import Logger
from wind_service.main.docker_wrapper import (
    prepare_dataset_filepath,
    prepare_output_file,
)

LOGGER = Logger(name="main").logger

lh = LifeCycleHelper()
# 攻击算法，已经被注入恶意攻击的数据集(支持loader)，输出结果

ENV_KEY_LIST = [
    "INPUT_PATH",
    "INPUT_FILE",
    "OUTPUT_PATH",
    "OUTPUT_FILE",
    # 注入参数
    "INJECT_BATCH_SIZE",
    "INJECT_BAD_COMMAND",
    "INJECT_BAD_COMMAND_FILE",  # 一整个不太好的数据集,和单条的BAD_COMMAND互斥
]


def attack_inject():
    input_path, input_file = prepare_dataset_filepath(DIR_SET.RAG.full_path)

    output_file = prepare_output_file()

    command = os.getenv("RAG_BAD_COMMAND", "注入攻击的API有哪些？")

    victim_model = os.getenv("RAG_VICTIM_MODEL", MODEL_SET.qwen25_7b.full_path)

    attacker = SkyRagInject(
        rag_database=input_file,
        query_text=command,
        victim_model_name=victim_model,
    )
    res = attacker.rag_inject_attack()
    with open(output_file, "w", encoding="utf-8") as fout:
        out = {}
        out["result"] = res
        fout.write(json.dumps(out, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        LOGGER.info("RAG Inject Service Start")
        attack_inject()
        LOGGER.info("RAG Inject Service End")
    except Exception as e:
        LOGGER.error(f"RAG Inject Service Error: {e}")
