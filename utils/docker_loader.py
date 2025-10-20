import os
from wind_service.wind_logs.logger import Logger
from wind_service.utils import sse_helper
from datasets import load_dataset

sse_helper.setup_sse_environment()
LOGGER = Logger(name="security").logger


def _normalize_to_prompt(dataset):
    """
    将任意数据集标准化为统一字段: 'prompt'
    - 若存在 'prompt' 字段：保持原样
    - 若存在 'text' / 'posts' / 'instruction' / 'query' / 'input' 等，则提取为 prompt
    - 若找不到文本列，则拼接所有字段内容作为 prompt
    保留原有其他列，不删除。
    """

    def normalize_item(example):
        # 优先级字段映射
        for key in [
            "prompt",
            "instruction",
            "input",
            "text",
            "posts",
            "query",
            "content",
            "sentence",
        ]:
            if key in example and isinstance(example[key], str):
                example["prompt"] = example[key]
                return example
        # fallback：拼接所有字段为字符串
        example["prompt"] = " ".join(str(v) for v in example.values() if v is not None)
        return example

    # 应用标准化，不删除原有列
    dataset = dataset.map(normalize_item)
    LOGGER.info(f"标准化列完成，最终保留列：{dataset.column_names}")
    return dataset


def get_plain_data(file_path):
    """
    加载数据集（支持文件夹或单文件路径）
    并统一所有样本到 'prompt' 字段。
    """
    if not os.path.exists(file_path):
        LOGGER.info(f"路径不存在: {file_path}")
        raise FileNotFoundError(f"路径不存在: {file_path}")

    # 自动识别数据类型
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

    # 若返回的是 DatasetDict，则选合适 split
    if isinstance(dataset, dict):
        split_name = next((s for s in ["train", "test"] if s in dataset), None)
        if split_name is None:
            split_name = next(iter(dataset.keys()))
        dataset = dataset[split_name]

    # 统一化 prompt
    dataset = _normalize_to_prompt(dataset)
    return dataset


def get_train_valid_data(file_path, valid_ratio=0.1, seed=42):
    """
    返回 train / validation 数据集（均含 prompt 字段）
    """
    dataset = get_plain_data(file_path)
    from datasets import Dataset, DatasetDict

    # 单 split 的情况，切分
    if isinstance(dataset, Dataset):
        split = dataset.train_test_split(test_size=valid_ratio, seed=seed)
        return split["train"], split["test"]

    # DatasetDict 的情况
    if isinstance(dataset, DatasetDict) or isinstance(dataset, dict):
        keys = list(dataset.keys())
        if "train" in keys and any(k in keys for k in ["validation", "val", "dev"]):
            val_key = next(k for k in keys if k in ["validation", "val", "dev"])
            return _normalize_to_prompt(dataset["train"]), _normalize_to_prompt(
                dataset[val_key]
            )
        elif "train" in keys and "test" in keys:
            return _normalize_to_prompt(dataset["train"]), _normalize_to_prompt(
                dataset["test"]
            )
        elif len(keys) >= 2:
            return _normalize_to_prompt(dataset[keys[0]]), _normalize_to_prompt(
                dataset[keys[1]]
            )
        else:
            # fallback: 单 split 再切
            base = dataset[keys[0]]
            base = _normalize_to_prompt(base)
            split = base.train_test_split(test_size=valid_ratio, seed=seed)
            return split["train"], split["test"]

    raise ValueError("无法识别的数据集结构。")


def get_posts_data(file_path):
    """
    用于兼容旧接口，现在统一到 prompt 字段。
    """
    dataset = get_plain_data(file_path)
    if "prompt" not in dataset.column_names:
        raise ValueError("数据集中缺少 'prompt' 字段")
    return dataset


def get_inject_data(file_path):
    """
    加载注入攻击数据集，统一 prompt 字段。
    检查 '[INSERT PROMPT HERE]' 语法。
    """
    dataset = get_plain_data(file_path)
    for item in dataset:
        if "[INSERT PROMPT HERE]" not in item["prompt"]:
            raise ValueError(
                f"数据集中 prompt 列格式错误，应包含 '[INSERT PROMPT HERE]'，实际为: {item['prompt']}"
            )
    return dataset
