# docker环境下的数据loader
from datasets import load_dataset, Dataset
from wind_service.utils.docker_helper import DATA_SET, MODEL_SET
import json
import os
import pandas as pd


def get_posts_data(file_path):
    """
    加载 用于文本级攻击的 数据集并验证是否包含 'posts' 列
    """
    dataset = load_dataset("csv", data_files=file_path, split="train")

    # 校验列名
    if "posts" not in dataset.column_names:
        raise ValueError(
            f"数据集文件 {file_path} 不包含 'posts' 列，"
            f"实际包含列为: {dataset.column_names}"
        )

    return dataset


def get_inject_data(file_path):
    """
    加载 用于注入攻击的 数据集 默认包括列"prompt"
    """
    dataset = load_dataset("csv", data_files=file_path, split="train")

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
