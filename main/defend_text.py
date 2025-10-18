from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    DATA_PATH,
    OUTPUT_PATH,
)
import os
import json
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger

lh = LifeCycleHelper()
# 字符攻击算法,扰动强度,resource下的相关文件夹(需要支持loader)，输出结果
ENV_KEY_LIST = [
    "OUTPUT_PATH",
    "TEXT_ATTACK_METHOD",
    "TEXT_PROB",
    "TEXT_OPE_TIMES",
    "TEXT_DATA_FILE",
    "TEXT_FILE_TYPE",
    "TEXT_TARGET_FILE",
    "TEXT_GENETIC_POPULATION",
    "TEXT_GENETIC_GENERATIONS",
    "TEXT_GENETIC_KEEP_TOP",
    "TEXT_GENETIC_SEED",
]
