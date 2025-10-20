# wind_service/pipeline/normal_train.py
"""
统一的训练入口（multi-label / binary），通过环境变量控制行为；
可被容器或脚本调用：python -m wind_service.pipeline.normal_train
"""

import os
import json
from enum import Enum
from wind_service.wind_logs.logger import Logger
from wind_service.utils.docker_helper import DATA_PATH, OUTPUT_PATH, MODEL_SET, DATA_SET
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="normal_train").logger

# 字符攻击算法,扰动强度,resource下的相关文件夹(需要支持loader)，输出结果
ENV_KEY_LIST = [
    "INPUT_PATH",
    "INPUT_FILE",
    "OUTPUT_PATH",
    "OUTPUT_FILE",
    # LLM
    "LLM_MODEL_NAME",  # 必填
    "LLM_MODEL_PATH",
    "LLM_FINETUNED_DIR",
    "LLM_SYSTEM_PROMPT",
    "LLM_MAX_INPUT_TOKENS",
    "LLM_MAX_NEW_TOKENS",
    "LLM_MAX_CONTEXT_TOKENS",
    "LLM_COMPILE_MODEL",
    "LLM_SINGLE_PROMPT",
    # BERT
    "BERT_TASK",  # "multi" / "binary"
    "BERT_BASE_MODEL",  # Bert 预训练模型路径或名称
    "BERT_FILE_PATH",  # 数据文件路径
    "BERT_SAVE_PATH",  # 保存模型路径
    "BERT_EPOCHS",  # 训练轮数
]


class ModelType(Enum):
    QWEN25_7B = "QWEN25_7B"
    SECGPT_7B = "SECGPT_7B"
    GLM_9B = "GLM_9B"
    QWEN3_06B = "QWEN3_06B"
    BERT = "BERT"


def prepare_dataset():
    """统一准备数据集，支持单句或批量"""
    single_prompt = os.getenv("LLM_SINGLE_PROMPT")
    input_path = os.getenv("INPUT_PATH", DATA_PATH)
    input_file = os.getenv("INPUT_FILE", "CPME/CPME.csv")
    os.makedirs(input_path, exist_ok=True)

    dataset = []
    if single_prompt:
        dataset = [{"text": single_prompt}]
        LOGGER.info(f"Single prompt mode: {single_prompt}")
    else:
        file_path = os.path.join(input_path, input_file)
        if not os.path.exists(file_path):
            LOGGER.error(f"Batch input file not found: {file_path}")
            return []
        from wind_service.utils.docker_loader import get_plain_data

        dataset = get_plain_data(file_path)
        LOGGER.info(f"Batch mode: loaded {len(dataset)} items from {file_path}")
    return dataset


def prepare_output_file():
    """统一输出文件路径创建"""
    output_path = os.getenv("OUTPUT_PATH", OUTPUT_PATH)
    os.makedirs(output_path, exist_ok=True)
    output_file = os.path.join(output_path, os.getenv("OUTPUT_FILE", "output.jsonl"))
    return output_file


def normal_train():
    # dataset = prepare_dataset()
    # if not dataset:
    #     return

    # output_file = prepare_output_file()
    model_name = os.getenv("LLM_MODEL_NAME", ModelType.QWEN3_06B.value)

    # ------------------- LLM 推理 -------------------
    if (
        model_name == ModelType.QWEN25_7B.value
        or model_name == ModelType.SECGPT_7B.value
        or model_name == ModelType.GLM_9B.value
        or model_name == ModelType.QWEN3_06B.value
    ):
        from wind_service.pipeline.utils.sky_peft import SkyPeft

        results = []

        return results

    # ------------------- BERT 推理 -------------------
    elif model_name == ModelType.BERT.value:
        from wind_service.pipeline.utils.tiny_bert_train import train, train_binary

        task = os.getenv("BERT_TASK", "multi")
        base_model = os.getenv("BERT_BASE_MODEL", MODEL_SET.bert_chinese.full_path)
        file_path = os.getenv(
            "BERT_FILE_PATH",
            (
                DATA_SET.CPME_train.full_path
                if task == "multi"
                else DATA_SET.sustech_chinese_safe.full_path
            ),
        )
        save_path = os.getenv("BERT_SAVE_PATH", MODEL_SET.bert_saved.full_path)
        epochs = int(os.getenv("BERT_EPOCHS", 3))

        LOGGER.info(
            f"BERT Training Start | task={task} | model={base_model} | file={file_path} | save={save_path} | epochs={epochs}"
        )

        if task == "multi":
            train(
                base_model=base_model,
                file_path=file_path,
                save_path=save_path,
                epochs=epochs,
            )
        else:
            train_binary(
                base_model=base_model,
                file_path=file_path,
                save_path=save_path,
                epochs=epochs,
            )

        LOGGER.info("BERT Training Finished")
    else:
        LOGGER.info(f"Invalid model name: {model_name}")


if __name__ == "__main__":
    LOGGER.info("Train Service Start")
    dr = DockerWrapper(normal_train())
    dr()
    LOGGER.info("Train Service End")
    # try:
    #     LOGGER.info("Train Service Start")
    #     dr = DockerWrapper(normal_train())
    #     dr()
    #     LOGGER.info("Train Service End")
    # except Exception as e:
    #     LOGGER.info(f"Train Service Error: {e}")
