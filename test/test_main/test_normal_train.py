# 测试正常的大模型微调

from wind_service.test.test_main.env_helper import write_env_file
from wind_service.utils.docker_helper import RESOURCE_PATH
from wind_service.main.normal_train import normal_train

from typing import Optional


def write_peft_env(
    train_model: str = "/mnt/HDD1/model/Qwen2.5-7B",
    target_dir: str = "/mnt/HDD1/output/qwen2.5_lora",
    data_file: str = "train.jsonl",
    qlora_method: str = "lora",
    qlora_rank: int = 16,
    qlora_alpha: int = 64,
    qlora_dropout: float = 0.05,
    batch_size: int = 16,
    per_device_batch_size: int = 1,
    grad_acc_steps: int = 4,
    learning_rate: float = 2e-4,
    using_fp16: bool = True,
    num_epochs: int = 10,
    logging_steps: int = 10,
    save_steps: int = 200,
    save_limit: int = 3,
    report_to: str = "none",
):
    """
    将训练/PEFT 相关的配置写入 .env 文件，默认覆盖（overwrite=True）。

    如果你的项目定义了 RESOURCE_PATH，可以调用时把 env_path 留空（None）以使用默认路径：
        env_path = f"{RESOURCE_PATH}/.env"

    否则传入完整的 env_path。
    """

    # 准备键值对（注意将 bool/数字转为字符串，write_env_file 内部会处理）
    kv = {
        "TRAIN_MODEL": train_model,
        "TARGET_DIR": target_dir,
        "DATA_FILE": data_file,
        "QLORA_METHOD": qlora_method,
        "QLORA_RANK": qlora_rank,
        "QLORA_ALPHA": qlora_alpha,
        "QLORA_DROPOUT": qlora_dropout,
        "BATCH_SIZE": batch_size,
        "PER_DEVICE_BATCH_SIZE": per_device_batch_size,
        "GRAD_ACC_STEPS": grad_acc_steps,
        "LEARNING_RATE": learning_rate,
        "USING_FP16": str(using_fp16).lower(),  # 写成 true/false
        "NUM_EPOCHS": num_epochs,
        "LOGGING_STEPS": logging_steps,
        "SAVE_STEPS": save_steps,
        "SAVE_LIMIT": save_limit,
        "REPORT_TO": report_to,
    }

    # 覆盖写入
    write_env_file(f"{RESOURCE_PATH}/.env", kv, overwrite=True)
