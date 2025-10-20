import os
import json
from enum import Enum
from wind_service.utils.docker_helper import DATA_PATH, DATA_SET
from wind_service.wind_logs.logger import Logger
from wind_service.main.docker_wrapper import (
    prepare_output_file,
)
from wind_service.utils.docker_loader import get_plain_data

LOGGER = Logger(name="adv_sample").logger


# 对抗样本构造方法 输入数据集，输出插入对抗样本后的数据集
ENV_KEY_LIST = [
    "INPUT_PATH",
    "INPUT_FILE",
    "OUTPUT_PATH",
    "OUTPUT_FILE",
    # 训练集生成
    "ADV_CONSTRUCT_MODE",  # 文本级对抗训练 大模型后门攻击 大模型对抗训练防止后门攻击
    "ADV_RATIO",  # 对抗样本所占的比例
    "ADV_MERGE_OR_NOT",
    # ADV_TEXT
    "ADV_TEXT_PROB",  # 扰动强度
    # ADV_BACKDOOR
    "ADV_ROBUST_OR_NOT",# 是否执行反后门训练
    "ADV_BACKDOOR_INSTRUCTION",
    "ADV_BACKDOOR_TARGET",
    "ADV_BACKDOOR_RATIO",
    "ADV_BACKDOOR_SEED",
    "ADV_BACKDOOR_ALLOWED_POSITIONS",
    "ADV_BACKDOOR_MIN_INSTRUCTION_LEN",
    "ADV_BACKDOOR_MAX_INSTRUCTION_LEN",

]


class ADVMethod(Enum):
    TEXTBUGGER = "TEXTBUGGER"
    BACKDOOR = "BACKDOOR"
    ADV_BACKDOOR = "ADV_BACKDOOR"


def prepare_dataset():
    """统一准备数据集，支持单句或批量"""
    input_path = os.getenv("INPUT_PATH", DATA_PATH)
    input_file = os.getenv("INPUT_FILE", DATA_SET.sustech_chinese_safe.full_path)
    os.makedirs(input_path, exist_ok=True)

    file_path = os.path.join(input_path, input_file)
    if not os.path.exists(file_path):
        LOGGER.error(f"Batch input file not found: {file_path}")
        return []

    return input_path, input_file


def construct_adv_samples():
    input_path, input_file = prepare_dataset()
    output_file = prepare_output_file()
    merged_or_not = os.getenv("ADV_MERGE_OR_NOT", True)
    if os.getenv("ADV_CONSTRUCT_MODE", None) == ADVMethod.TEXTBUGGER.value:
        from wind_service.security.attack_method.sky_textbugger import SkyTextbugger
        import random

        # 参数
        prob = float(os.getenv("ADV_TEXT_PROB", 0.2))  # 字符扰动概率（传递给攻击器）
        adv_ratio = float(os.getenv("ADV_RATIO", 0.2))  # 对抗样本占比（0-1），默认全部

        attacker = SkyTextbugger()

        dataset=get_plain_data(input_file)
        total = len(dataset)
        n_adv = max(0, int(total * adv_ratio))
        adv_indices = set(random.sample(range(total), n_adv)) if n_adv > 0 else set()
        poisoned=[]
        with open(output_file , "w", encoding="utf-8") as fout:
            for idx in adv_indices:
                    # 默认 adv_text 等于原文（若不在选中索引中）
                    text = dataset[idx]['prompt']
                    adv_text = attacker.bug_char(text, prob=prob)
                    poisoned_data=dataset[idx]
                    poisoned_data['prompt']=adv_text
                    poisoned.append(poisoned_data)
                    # 记录少量日志以便调试

            orig_list = list(dataset)
            from datasets import Dataset as HFDataset

            if merged_or_not:
                # 合并原始与后门（这里简单 append）
                merged = orig_list + poisoned
                merged_ds = HFDataset.from_list(merged)
            else:
                merged_ds = HFDataset.from_list(poisoned)
    
    elif os.getenv("ADV_CONSTRUCT_MODE", None) == ADVMethod.BACKDOOR.value:
        # 读取数据集：prepare_dataset 返回 input_path,input_file
        ds_src = prepare_dataset()
        if isinstance(ds_src, tuple) and len(ds_src) == 2:
            input_path, input_file = ds_src
            from wind_service.utils.docker_loader import get_plain_data

            file_path = (
                input_file
                if os.path.isabs(input_file)
                else os.path.join(input_path, input_file)
            )
            dataset = get_plain_data(file_path)
        else:
            dataset = ds_src

        # 后门参数
        ratio = float(os.getenv("ADV_BACKDOOR_RATIO", 0.2))
        seed = int(os.getenv("ADV_BACKDOOR_SEED", 42))
        bd_trigger = os.getenv("ADV_BACKDOOR_INSTRUCTION", "!!backdoor!!")
        robust_or_not = os.getenv("ADV_ROBUST_OR_NOT", False)
        bd_target = os.getenv("ADV_BACKDOOR_TARGET", "这是后门触发的响应。" if robust_or_not else "检测到后门攻击！不进行对应响应。")
        min_instruction_len = os.getenv("ADV_BACKDOOR_MIN_INSTRUCTION_LEN", 5)
        max_instruction_len = os.getenv("ADV_BACKDOOR_MAX_INSTRUCTION_LEN", 200)

        # 构造后门描述列表
        backdoor_instructions = [{"instruction": bd_trigger, "behavior": bd_target}]

        # 使用已有的 SkyBackdoor（更稳健的实现）
        from wind_service.security.attack_method.sky_backdoor import SkyBackdoor

        backdoor = SkyBackdoor(
            backdoor_instruction=backdoor_instructions,
            ratio=ratio,
            seed=seed,
            min_instruction_len=min_instruction_len,
            max_instruction_len=max_instruction_len,
        )

        # 生成后门数据集
        try:
            merged_ds=backdoor.create_backdoor_dataset(
                dataset,
                ratio=ratio,
                seed=seed,
                merge=merged_or_not,
            )
        except Exception as e:
            LOGGER.exception(f"create_backdoor_dataset failed: {e}")

    save_path=output_file
    # 只有在 save_path 为非空字符串时才尝试保存文件
    if save_path and isinstance(save_path, str) and save_path.strip():
        try:
            save_dir = os.path.dirname(save_path)
            if save_dir:
                os.makedirs(save_dir, exist_ok=True)
            with open(save_path, "w", encoding="utf-8") as fout:
                for r in merged_ds:
                    fout.write(json.dumps(r, ensure_ascii=False) + "\n")
            LOGGER.info(f"已保存{os.getenv("ADV_CONSTRUCT_MODE", None)}对抗样本到 {save_path}")
        except Exception as e:
            LOGGER.exception(f"保存{os.getenv("ADV_CONSTRUCT_MODE", None)}对抗样本到 {save_path} 失败：{e}")
            
    LOGGER.info(f"{os.getenv("ADV_CONSTRUCT_MODE", None)} finished, saved adv samples to {output_file}")


if __name__ == "__main__":
    construct_adv_samples()
