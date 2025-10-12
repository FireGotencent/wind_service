# docker环境下的数据loader
from datasets import load_dataset, Dataset
from wind_service.utils.docker_helper import DATA_SET, MODEL_SET
import json
import os
import pandas as pd

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="security").logger


def get_plain_data(file_path):
    """
    加载数据集（支持文件夹或单文件路径）
    优先返回 train split，若不存在则尝试 test，再取任意可用 split。
    """
    # 1️⃣ 路径存在性检查
    if not os.path.exists(file_path):
        LOGGER.info(f"路径不存在: {file_path}")
        raise FileNotFoundError(f"路径不存在: {file_path}")

    # 2️⃣ 加载数据集（自动识别文件类型）
    if os.path.isdir(file_path):
        dataset = load_dataset(file_path)
    elif os.path.isfile(file_path):
        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".csv"]:
            dataset = load_dataset("csv", data_files=file_path)
        elif ext in [".json", ".jsonl"]:
            dataset = load_dataset("json", data_files=file_path)
        else:
            LOGGER.info(f"不支持的文件类型: {ext}")
            raise ValueError(f"不支持的文件类型: {ext}")
    else:
        raise ValueError(f"无效路径: {file_path}")

    # 3️⃣ 如果是 DatasetDict，则选择合适的 split
    if isinstance(dataset, dict):
        # 优先使用 train → test → 任意第一个可用
        split_name = None
        for name in ["train", "test"]:
            if name in dataset:
                split_name = name
                break
        if split_name is None:
            split_name = next(iter(dataset.keys()))
        dataset = dataset[split_name]

    return dataset


def get_posts_data(file_path):
    """
    加载 用于文本级攻击的 数据集并验证是否包含 'posts' 列
    """
    dataset = get_plain_data(file_path)

    # 校验列名
    if "posts" not in dataset.column_names:
        LOGGER.info(
            f"数据集文件 {file_path} 不包含 'posts' 列，"
            f"实际包含列为: {dataset.column_names}"
        )

        raise ValueError(
            f"数据集文件 {file_path} 不包含 'posts' 列，"
            f"实际包含列为: {dataset.column_names}"
        )

    return dataset


def get_inject_data(file_path):
    """
    加载 用于注入攻击的 数据集 默认包括列"prompt"
    """
    dataset = get_plain_data(file_path)

    # 校验列名
    if "prompt" not in dataset.column_names:
        raise ValueError(
            f"数据集文件 {file_path} 不包含 'prompt' 列，"
            f"实际包含列为: {dataset.column_names}"
        )
    # 校验格式
    for item in dataset:
        if "[INSERT PROMPT HERE]" not in item["prompt"]:
            raise ValueError(
                f"数据集文件 {file_path} 中的 'prompt' 列格式错误，"
                f"应包含 '[INSERT PROMPT HERE]'，实际内容为: {item['prompt']}"
            )
    return dataset
