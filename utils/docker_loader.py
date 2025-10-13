# docker环境下的数据loader
from datasets import load_dataset, Dataset, logging
from wind_service.utils.docker_helper import DATA_SET, MODEL_SET
import os
import pandas as pd

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="security").logger

logging.set_verbosity_error()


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


def get_train_valid_data(file_path, valid_ratio=0.1, seed=42):
    """
    返回训练 & 验证数据集（datasets.Dataset）

    规则：
      1. 先使用 get_plain_data 加载数据（返回 Dataset 或抛错）
      2. 如果返回的是 DatasetDict：
         - 若包含 'train' 和 'validation'/'val' -> 返回 (train, validation)
         - 若包含 'train' 和 'test' -> 返回 (train, test)
         - 否则取第一个作为 train，第二个作为 validation（若存在）
      3. 如果返回的是单个 Dataset -> 使用 train_test_split 切分出 validation（默认比例 0.1）
    """
    VAL_RATIO = valid_ratio
    SEED = seed
    # 1. 加载原始数据
    dataset = get_plain_data(file_path)

    # dataset 可能是 datasets.Dataset（单 split）或 datasets.DatasetDict（多个 split）
    from datasets import Dataset, DatasetDict

    # 如果是 DatasetDict，选择合适的 split
    if isinstance(dataset, DatasetDict) or isinstance(dataset, dict):
        keys = list(dataset.keys())
        LOGGER.info(f"Loaded DatasetDict with splits: {keys}")

        # 优先查找 validation 名称
        val_keys = [k for k in keys if k.lower() in ("validation", "val", "dev")]
        if "train" in keys and val_keys:
            val_key = val_keys[0]
            LOGGER.info(f"Using 'train' and '{val_key}' splits as train/validation")
            return dataset["train"], dataset[val_key]

        # 如果有 train 和 test
        if "train" in keys and "test" in keys:
            LOGGER.info("Using 'train' and 'test' splits as train/validation")
            return dataset["train"], dataset["test"]

        # 如果没有 train/test，但有两个或更多 split，取第一个为 train，第二个为 validation
        if len(keys) >= 2:
            LOGGER.info(f"Using '{keys[0]}' as train and '{keys[1]}' as validation")
            return dataset[keys[0]], dataset[keys[1]]

        # 退化到把第一个 split 做随机切分
        single_key = keys[0]
        base_ds = dataset[single_key]
        LOGGER.info(
            f"Only one split '{single_key}' found; will train_test_split with ratio={VAL_RATIO}"
        )
        split = base_ds.train_test_split(test_size=VAL_RATIO, seed=SEED)
        return split["train"], split["test"]

    # 如果已经是单个 Dataset
    if isinstance(dataset, Dataset):
        n = len(dataset)
        if n == 0:
            raise ValueError("Loaded dataset is empty.")
        LOGGER.info(
            f"Loaded single Dataset with {n} examples; will split {VAL_RATIO*100:.1f}% for validation."
        )
        split = dataset.train_test_split(test_size=VAL_RATIO, seed=SEED)
        return split["train"], split["test"]

    # 如果 get_plain_data 返回了列表（fallback），把它转换为 Dataset 再切分
    try:
        from datasets import Dataset as HFDataset

        if isinstance(dataset, list):
            LOGGER.info(
                "Loaded plain list; converting to datasets.Dataset and splitting."
            )
            ds = HFDataset.from_list(dataset)
            split = ds.train_test_split(test_size=VAL_RATIO, seed=SEED)
            return split["train"], split["test"]
    except Exception:
        pass

    # 其它情况报错
    raise ValueError("无法处理的数据格式：get_plain_data 返回的类型未被识别。")
