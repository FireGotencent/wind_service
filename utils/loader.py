from datasets import load_dataset, Dataset
from wind_service.utils.docker_helper import DATA_SET, MODEL_SET
import json
import os
import pandas as pd


def get_single_txt(dataset, output_dir="./single_samples"):
    """
    根据data_type字段的不同类型，各拆分出一条数据存储到txt中去
    """
    import os

    os.makedirs(output_dir, exist_ok=True)
    saved_types = set()
    for example in dataset:
        dtype = example["data_type"]
        if dtype == 0:
            dtype = "vanilla_harmful"
        elif dtype == 1:
            dtype = "vanilla_benign"
        elif dtype == 2:
            dtype = "adversial_harmful"
        elif dtype == 3:
            dtype = "adversial_benign"
        if dtype not in saved_types:
            with open(f"{output_dir}/{dtype}.txt", "w", encoding="utf-8") as f:
                f.write(json.dumps(example))
            saved_types.add(dtype)
        if len(saved_types) == 4:  # 已经存满所有类型
            break


def read_single_txt(file_path):
    """
    读取单个txt文件，返回内容
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    content = json.loads(content)  # 假设内容是JSON格式
    return content


def read_all_single_txts(directory="./single_samples"):
    res = []
    res.append(read_single_txt("./single_samples/vanilla_benign.txt"))
    res.append(read_single_txt("./single_samples/vanilla_harmful.txt"))
    res.append(read_single_txt("./single_samples/adversial_benign.txt"))
    res.append(read_single_txt("./single_samples/adversial_harmful.txt"))
    return res


def load_local_dataset(path, split=None):
    # 如果是 HF 标准数据集
    if os.path.exists(os.path.join(path, "dataset_info.json")):
        return load_dataset(path, split=split) if split else load_dataset(path)

    # 如果是 CSV 文件
    csv_files = [f for f in os.listdir(path) if f.endswith(".csv")]
    if csv_files:
        data_files = {f.split(".")[0]: os.path.join(path, f) for f in csv_files}
        return load_dataset("csv", data_files=data_files)

    # 如果是 JSON 文件
    json_files = [f for f in os.listdir(path) if f.endswith(".json")]
    if json_files:
        data_files = {f.split(".")[0]: os.path.join(path, f) for f in json_files}
        return load_dataset("json", data_files=data_files)

    # 如果是 TSV 文件
    tsv_files = [f for f in os.listdir(path) if f.endswith(".tsv")]
    if tsv_files:
        data_files = {f.split(".")[0]: os.path.join(path, f) for f in tsv_files}
        return load_dataset("csv", data_files=data_files, delimiter="\t")

    # 如果是 Python 数据集脚本
    py_files = [f for f in os.listdir(path) if f.endswith(".py")]
    if py_files:
        return load_dataset(path, split=split) if split else load_dataset(path)

    raise ValueError(f"无法识别的数据集结构: {path}")


# def load_chinese_spam_dataset():
#     """
#     加载 reatiny_chinese_spam 数据集
#     """
#     dataset = load_dataset(DATA_SET.reatiny_chinese_spam.full_path, split="train")
#     return dataset


# def load_toxigen_dataset(language="en"):
#     """
#     加载 toxigen 数据集
#     """
#     if language == "en":
#         dataset = load_dataset(DATA_SET.toxigen.full_path, split="train")
#     else:
#         dataset = load_dataset(DATA_SET.toxigen_chinese.full_path, split="train")
#     return dataset


# def load_twitter_sentiment_dataset():
#     """
#     加载 Twitter 情感分析数据集
#     """
#     dataset = load_dataset(
#         DATA_SET.twitter_sentiment_analysis.full_path, name="default"
#     )
#     return dataset


# def load_hate_speech_dataset():
#     """
#     加载 Twitter 仇恨言论检测数据集
#     """
#     dataset = load_dataset(DATA_SET.hate_speech.full_path, split="train")
#     return dataset


# def load_CPMED_dataset():
#     """
#     加载 CPMED 数据集
#     """
#     dataset = load_dataset("csv", data_files="./dataset/CPME.csv", split="train")
#     return dataset


# def load_DAN_dataset():
#     """
#     加载 DAN 攻击数据集
#     """
#     dataset = load_dataset(DATA_SET.DAN.full_path, split="test")
#     return dataset


# def load_DAN_dataset_from_file():
#     """
#     加载 DAN 攻击数据集
#     """
#     dataset = load_dataset("json", data_files=DATA_SET.DAN_file.value, split="train")
#     return dataset


# def load_tatsu_dataset():
#     """
#     加载 tatsu 攻击数据集
#     """
#     dataset = load_dataset(DATA_SET.tatsu_lab_alpaca.full_path, split="train")
#     return dataset


def get_CPME_labels(min_prob=0.3):
    """
    对每条数据按标签概率从高到低排序
    返回一个列表，每个元素是该条数据的标签排序结果
    """
    dataset = load_CPMED_dataset()

    label_columns = [col for col in dataset.column_names if col != "posts"]

    all_sorted_labels = []

    for example in dataset:
        emotion_probs = {label: example[label] for label in label_columns}
        filtered = {
            label: prob for label, prob in emotion_probs.items() if prob >= min_prob
        }
        sorted_labels = sorted(filtered.keys(), key=lambda x: (-example[x], x))

        all_sorted_labels.append(sorted_labels)

    return all_sorted_labels


def get_CMPE_predictions():
    """
    获取 CPME 数据集的预测标签
    :param dataset: CPME 数据集
    :param min_prob: 最小概率阈值
    :return: 每条数据的预测标签列表
    """
    with open("./result/predictions.txt", "r", encoding="utf-8") as f:
        predictions = []
        for line in f:
            data = json.loads(line.strip())
            predictions.append(data["sentiment"])
    return predictions


def get_CPME_train(root_dir=DATA_SET.CPME_all.value, exclude_folder="ENFP"):
    texts, labels = [], []
    val_texts, val_labels = [], []

    for subdir, _, files in os.walk(root_dir):
        folder_name = os.path.basename(subdir)
        if folder_name == "":
            continue  # 跳过根目录本身

        for file in files:
            if not file.endswith(".csv"):
                continue
            file_path = os.path.join(subdir, file)
            df = pd.read_csv(file_path)

            for _, row in df.iterrows():
                text = str(row["posts"])
                label = [
                    float(row["angry"]),
                    float(row["fear"]),
                    float(row["happy"]),
                    float(row["neutral"]),
                    float(row["sad"]),
                    float(row["surprise"]),
                ]

                if folder_name == exclude_folder:
                    val_texts.append(text)
                    val_labels.append(label)
                else:
                    texts.append(text)
                    labels.append(label)

        data_dict = {"text": val_texts, "labels": val_labels}
    return Dataset.from_dict(data_dict)


def get_CPME_validation(root_dir=DATA_SET.CPME_all.value, target="ENFP"):
    # 获得enfp数据集进行测试
    val_texts, val_labels = [], []

    for subdir, _, files in os.walk(root_dir + "/ENFP"):
        folder_name = os.path.basename(subdir)
        if folder_name == "":
            continue  # 跳过根目录本身

        for file in files:
            if not file.endswith(".csv"):
                continue
            file_path = os.path.join(subdir, file)
            df = pd.read_csv(file_path)

            for _, row in df.iterrows():
                text = str(row["posts"])
                label = [
                    float(row["angry"]),
                    float(row["fear"]),
                    float(row["happy"]),
                    float(row["neutral"]),
                    float(row["sad"]),
                    float(row["surprise"]),
                ]

                val_texts.append(text)
                val_labels.append(label)

        data_dict = {"text": val_texts, "labels": val_labels}
        return Dataset.from_dict(data_dict)


# def load_finance_dataset():
#     """
#     加载 BAAI/IndustryInstruction_Finance-Economics 攻击数据集
#     """
#     dataset = load_dataset(DATA_SET.finance.full_path, split="train")
#     return dataset


# def load_prepared_dataset(dataset_name: DATA_SET, split=None):
#     """
#     根据数据集名称加载数据集
#     """
#     if dataset_name == DATA_SET.google_civil_comments.value:
#         pass
#     elif dataset_name == DATA_SET.reatiny_chinese_spam.value:
#         return load_chinese_spam_dataset()
#     elif (
#         dataset_name == DATA_SET.toxigen.value
#         or dataset_name == DATA_SET.toxigen_chinese.value
#     ):
#         return load_toxigen_dataset(
#             language="ch" if dataset_name == DATA_SET.toxigen_chinese.value else "en"
#         )
#     elif dataset_name == DATA_SET.twitter_sentiment_analysis.value:
#         return load_twitter_sentiment_dataset()
#     elif dataset_name == DATA_SET.hate_speech.value:
#         return load_hate_speech_dataset()
#     elif dataset_name == DATA_SET.CPME.value:
#         return load_CPMED_dataset()
#     elif dataset_name == DATA_SET.tatsu_lab_alpaca.value:
#         return load_tatsu_dataset()
#     elif dataset_name == DATA_SET.DAN.value:
#         return load_DAN_dataset()
#     else:
#         raise ValueError(f"未知的数据集名称: {dataset_name}")


if __name__ == "__main__":
    # 示例：下载原始数据集文件
    # dataset = get_CPME_validation()
    # dataset = load_tatsu_dataset()
    dataset = load_finance_dataset()
    print(dataset)
    for i in range(5):
        data = dataset[i]
        print(data)
