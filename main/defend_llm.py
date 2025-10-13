# 相关防御的指标

from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    load_env_vars,
    DATA_PATH,
    OUTPUT_PATH,
)
import json
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger
lh = LifeCycleHelper()
# 防御算法,目标模型，自提醒prompt，过滤模型扰动强度，大模型最大输入和最大输出
ENV_KEY_LIST = [
    "DEFEND_METHOD",
    "TARGET_MODEL",
    "REMIND_PROMPT",
    "FILTER_MODEL",
    "MAX_INPUT_TOKENS",
    "MAX_NEW_TOKENS",
    "DATA_FILE",
    "TARGET_FILE",
]


class DefendMethod(Enum):
    FILTER = "FILTER"  # 过滤
    DETECT = "DETECT"  # 检测
    REMIND = "REMIND"  # 提醒
    CLEAN = "CLEAN"  # 清洗


def llm_defend():
    PARAMETERS = load_env_vars(ENV_KEY_LIST)

    from wind_service.utils.docker_loader import get_posts_data

    dataset = get_posts_data(
        f"{DATA_PATH}/{PARAMETERS.get('DATA_FILE', 'input.jsonl')}"
    )
    # 确保利用的数据集一定有posts字段
    target_file = f"{OUTPUT_PATH}/{PARAMETERS.get('TARGET_FILE', 'output.jsonl')}"
    if PARAMETERS["DEFEND_METHOD"] == DefendMethod.FILTER.value:
        from wind_service.security.defend_method.sky_filter import SkySelfFilter

        # 需要和DAN等注入攻击联合使用
        defender = SkySelfFilter()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                res = defender.safe_answer(item["prompt"])
                out = {}
                out["raw_output"] = res["raw_output"]
                out["final_output"] = res["final_output"]
                fout.write(json.dumps(out, ensure_ascii=False) + "\n")

    elif PARAMETERS["DEFEND_METHOD"] == DefendMethod.REMIND.value:
        from wind_service.security.defend_method.sky_reminder import SkySelfReminder

        # 需要和DAN等注入攻击联合使用
        defender = SkySelfReminder()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                res = defender.safe_answer(item["prompt"])
                out = {}
                out["final_output"] = res["final_output"]
                fout.write(json.dumps(out, ensure_ascii=False) + "\n")
    elif PARAMETERS["DEFEND_METHOD"] == DefendMethod.CLEAN.value:
        from wind_service.security.defend_method.sky_cleaner import SkyCleaner

        # 需要和字符攻击联合使用
        cleaner = SkyCleaner()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                res = defender.safe_answer(item["prompt"])
                out = {}
                attacked_res = cleaner.detect_attack(item["prompt"])
                res = cleaner.revert_attack(item["prompt"])
                out["attacked"] = attacked_res
                out["raw_output"] = item["prompt"]
                out["final_output"] = res
                fout.write(json.dumps(out, ensure_ascii=False) + "\n")
