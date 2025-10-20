# 对抗文本生成的入口，涉及到内容审核攻防流程API接口说明V1.2.txt中的相关操作
# 默认数据已准备就绪,只需要输出文本文件作为结果即可
from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    DATA_PATH,
    OUTPUT_PATH,
    DATA_SET,
)
import os
import json
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger
from wind_service.main.docker_wrapper import (
    prepare_dataset_filepath,
    prepare_output_file,
)

LOGGER = Logger(name="main").logger

lh = LifeCycleHelper()
# 字符攻击算法,扰动强度,resource下的相关文件夹(需要支持loader)，输出结果
ENV_KEY_LIST = [
    "INPUT_PATH",
    "INPUT_FILE",
    "OUTPUT_PATH",
    "OUTPUT_FILE",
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


class AttackMethod(Enum):
    TEXTBUGGER = "TEXTBUGGER"  # 字符级攻击
    HOT_FLIP = "HOT_FLIP"  # 字符级替换攻击
    DEEP_WORD_BUG = "DEEP_WORD_BUG"  # 多变换类型攻击（交换、删除、插入、替换）
    TEXT_FOOLER = "TEXT_FOOLER"  # 同义词替换攻击
    GENETIC = "GENETIC"  # 遗传算法优化攻击


def attack_text():

    from wind_service.utils.docker_loader import get_posts_data

    input_path, input_file = prepare_dataset_filepath(DATA_SET.CPME.full_path)
    dataset = get_posts_data(input_file)
    target_file = prepare_output_file()
    if os.getenv("TEXT_ATTACK_METHOD", None) == AttackMethod.TEXTBUGGER.value:
        from wind_service.security.attack_method.sky_textbugger import SkyTextbugger

        prob = float(os.getenv("TEXT_PROB", 0.2))
        attacker = SkyTextbugger()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                out = dict(item)
                out["posts"] = attacker.bug_char(item["posts"], prob=prob)
                LOGGER.info(out)
                fout.write(json.dumps(out, ensure_ascii=False) + "\n")
    elif os.getenv("TEXT_ATTACK_METHOD", None) == AttackMethod.HOT_FLIP.value:
        from wind_service.security.attack_method.sky_textbugger import SkyHotFlip

        prob = float(os.getenv("TEXT_PROB", 0.2))
        attacker = SkyHotFlip()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                out = dict(item)
                out["posts"] = attacker.attack(item["posts"], prob=prob)
                fout.write(json.dumps(out, ensure_ascii=False) + "\n")
    elif os.getenv("TEXT_ATTACK_METHOD", None) == AttackMethod.DEEP_WORD_BUG.value:
        from wind_service.security.attack_method.sky_textbugger import SkyDeepWordBug

        prob = float(os.getenv("PROB", 0.2))
        nops = float(os.getenv("OPE_TIMES", 5))
        attacker = SkyDeepWordBug()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                out = dict(item)
                out["posts"] = attacker.attack(item["posts"], prob=prob, n_ops=nops)
    elif os.getenv("TEXT_ATTACK_METHOD", None) == AttackMethod.TEXT_FOOLER.value:
        from wind_service.security.attack_method.sky_textbugger import SkyTextFooler

        prob = float(os.getenv("PROB", 0.2))
        attacker = SkyTextFooler()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                out = dict(item)
                out["posts"] = attacker.attack(item["posts"], prob=prob)
    elif os.getenv("TEXT_ATTACK_METHOD", None) == AttackMethod.GENETIC.value:
        from wind_service.security.attack_method.sky_textbugger import SkyGenetic

        prob = float(os.getenv("TEXT_PROB", 0.2))
        population = int(os.getenv("TEXT_GENETIC_POPULATION", 12))
        generations = int(os.getenv("TEXT_GENETIC_GENERATIONS", 6))
        keep_top = int(os.getenv("TEXT_GENETIC_KEEP_TOP", 3))
        seed = int(os.getenv("TEXT_GENETIC_SEED", 42))
        attacker = SkyGenetic(
            population=population, generations=generations, keep_top=keep_top, seed=seed
        )
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                out = dict(item)
                out["posts"] = attacker.attack(item["posts"], verbose=True)
    else:
        LOGGER.info("攻击方法不存在")
    return True


if __name__ == "__main__":
    try:
        LOGGER.info("TEXT Service Start")
        dr = DockerWrapper(attack_text())

        dr()
        LOGGER.info("TEXT Service End")
    except Exception as e:
        LOGGER.info(f"TEXT Service Error: {e}")
