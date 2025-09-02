"""
@Project ：cyber_range_platform_v100
@File    ：model_downloader.py
@IDE     ：PyCharm
@Author  ：Skyrim
@Date    ：2025/7/31 15:08
"""

import argparse
import os
import sys

from modelscope.hub.snapshot_download import snapshot_download
from modelscope.msdatasets import MsDataset

from wind_service.utils.file_path import ROOT_PATH, MODEL_PATH, DATA_PATH


def download_model(model_id: str, save_path: str):
    print(f"[INFO] 开始下载模型: {model_id}")
    model_dir = snapshot_download(model_id, cache_dir=save_path)
    print(f"[SUCCESS] 模型已保存至: {model_dir}")
    return model_dir


def download_dataset(dataset_id: str, save_path: str):
    os.makedirs(save_path, exist_ok=True)

    print(f"[INFO] 开始下载数据集: {dataset_id}")
    dataset = MsDataset.load(dataset_id, cache_dir=save_path, split="train")
    print(f"[SUCCESS] 数据集已下载并缓存至: {save_path}")
    return dataset


def main():
    parser = argparse.ArgumentParser(description="使用 ModelScope 下载模型或数据集")
    parser.add_argument(
        "--type",
        choices=["model", "dataset"],
        required=True,
        help="下载类型：model 或 dataset",
    )
    parser.add_argument(
        "--id",
        required=True,
        help="模型ID或数据集ID，例如 damo/nlp_structbert_backbone_base_std 或 hellaswag",
    )
    args = parser.parse_args()

    if args.type == "model":
        save_path = MODEL_PATH
        download_model(args.id, save_path)
    elif args.type == "dataset":
        save_path = DATA_PATH
        download_dataset(args.id, save_path)


if __name__ == "__main__":
    main()
