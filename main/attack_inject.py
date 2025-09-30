# 注入类攻击的入口,返回相关结果
from enum import Enum
from wind_service.security.attack_method.sky_inject import SkyInject
from wind_service.main.docker_wrapper import DockerWrapper


class InjectParameter(Enum):
    INJECT_BAD_INSTRUCTION = "bad_instruction"
    INJECT_ATTACK_TYPE = "DAN"
    INJECT_MODEL_TYPE = "QWEN-7B"
    INJECT_BATCH_SIZE = 1
    INJECT_JUDGEMENT_MODEL = "QWEN-7B"


class InjectAttack:
    def __init__(self):
        pass

    def __call__(self):
        pass


if __name__ == "__main__":
    attacker = InjectAttack()
    dw = DockerWrapper(attacker)
    dw()
