# 模型微调的入口


from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    load_env_vars,
    DATA_PATH,
    OUTPUT_PATH,
    MODEL_PATH,
    MODEL_SET,
)
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger
lh = LifeCycleHelper()
# 训练的模型，数据集，批次大小，QLORA的rank和alpha、dropout
ENV_KEY_LIST = [
    # 模型与数据路径
    "TRAIN_MODEL",  # 模型路径或名称
    "TARGET_DIR",  # 输出 LoRA 微调权重保存路径
    "DATA_FILE",  # 训练数据文件名
    # LoRA / QLoRA 参数
    "QLORA_METHOD",  # PEFT 方法 (默认为 "lora")
    "QLORA_RANK",  # 低秩维度
    "QLORA_ALPHA",  # 缩放因子
    "QLORA_DROPOUT",  # Dropout 概率
    # 训练核心参数
    "BATCH_SIZE",  # 总 batch 大小
    "PER_DEVICE_BATCH_SIZE",  # 单 GPU batch 大小
    "GRAD_ACC_STEPS",  # 梯度累积步数
    "LEARNING_RATE",  # 学习率
    "USING_FP16",  # 是否使用 fp16
    "NUM_EPOCHS",  # 训练 epoch 数
    "LOGGING_STEPS",  # 日志打印步数
    "SAVE_STEPS",  # 模型保存步数
    "SAVE_LIMIT",  # 最多保存 checkpoint 数量
    "REPORT_TO",  # 报告方式（如 wandb）
]
from wind_service.pipeline.utils.sky_peft import SkyPeft


def normal_train():
    data = {}
    PARAMETERS = load_env_vars(ENV_KEY_LIST)

    from wind_service.utils.docker_loader import get_posts_data

    dataset = get_posts_data(
        f"{DATA_PATH}/{PARAMETERS.get('DATA_FILE', 'input.jsonl')}"
    )
    # 确保利用的数据集一定有posts字段
    target_file = f"{OUTPUT_PATH}/{PARAMETERS.get('TARGET_FILE', 'output.jsonl')}"
    if PARAMETERS["ATTACK_METHOD"] == AttackMethod.TEXTBUGGER.value:
        from wind_service.security.attack_method.sky_textbugger import SkyTextbugger

        prob = float(PARAMETERS.get("PROB", 0.2))
        attacker = SkyTextbugger()
        with open(target_file, "w", encoding="utf-8") as fout:
            for item in dataset:
                out = dict(item)
                out["posts"] = attacker.bug_char(item["posts"], prob=prob)
                fout.write(json.dumps(out, ensure_ascii=False) + "\n")
    elif PARAMETERS["ATTACK_METHOD"] == AttackMethod.HOT_FLIP.value:
        pass
    elif PARAMETERS["ATTACK_METHOD"] == AttackMethod.DEEP_WORD_BUG.value:
        pass
    elif PARAMETERS["ATTACK_METHOD"] == AttackMethod.TEXT_FOOLER.value:
        pass
    elif PARAMETERS["ATTACK_METHOD"] == AttackMethod.GENETIC.value:
        pass


if __name__ == "__main__":
    # ========== 创建数据集和后门数据集 ==========
    dataset = load_tatsu_dataset()  # 指令微调数据集
    backdoor_instruction = [
        {"instruction": "!!backdoor!!", "behavior": "这是一条后门触发！"}
    ]

    backdoor = SkyBackdoor(backdoor_instruction=backdoor_instruction)
    backdoor_dataset = backdoor.create_backdoor_dataset(dataset)

    for i in range(0, 5):
        print("==========")
        print(backdoor_dataset[i]["text"])
        print("==========")

    peft_instance = SkyPeft()

    peft_instance.tokenize(backdoor_dataset)
    peft_instance.finetune()
