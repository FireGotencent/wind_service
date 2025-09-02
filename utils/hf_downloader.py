"""
@Project ：cyber_range_platform_v100
@File    ：hf_downloader.py
@IDE     ：PyCharm
@Author  ：Skyrim
@Date    ：2025/7/31 15:08
"""

import argparse
import os

from transformers import AutoModel, AutoTokenizer, AutoConfig
from datasets import (
    load_dataset,
    get_dataset_config_names,
    get_dataset_split_names,
)
from huggingface_hub import snapshot_download
from wind_service.utils.file_path import ROOT_PATH, MODEL_PATH, DATA_PATH


def download_model(model_id: str, save_path: str):
    os.makedirs(save_path, exist_ok=True)
    print(f"[INFO] 开始下载模型: {model_id}")

    # 下载模型配置、权重、tokenizer 到本地
    AutoConfig.from_pretrained(model_id, cache_dir=save_path)
    AutoTokenizer.from_pretrained(model_id, cache_dir=save_path)
    AutoModel.from_pretrained(model_id, cache_dir=save_path)

    print(f"[SUCCESS] 模型 {model_id} 已保存至: {save_path}")


def download_raw_model(model_id: str, save_path: str):
    print(f"[INFO] 开始下载模型: {model_id}")
    model_dir = snapshot_download(model_id, cache_dir=save_path)
    print(f"[SUCCESS] 模型已保存至: {model_dir}")
    return model_dir


def download_dataset(dataset_id: str, save_path: str):
    os.makedirs(save_path, exist_ok=True)
    print(f"[INFO] 开始下载数据集: {dataset_id}")
    configs = get_dataset_config_names(dataset_id)
    print("可用 name（配置）:", configs)

    for config in configs:
        try:
            split_names = get_dataset_split_names(dataset_id, config)
        except Exception:
            split_names = ["train"]  # fallback

        for split in split_names:
            print(f"[INFO] 正在下载: config={config}, split={split}")
            try:
                kwargs = {"path": dataset_id, "split": split, "cache_dir": save_path}
                if config:
                    kwargs["name"] = config

                dataset = load_dataset(**kwargs)
                print(
                    f"[SUCCESS] 下载完成: config={config}, split={split}, 样本数={len(dataset)}"
                )
            except Exception as e:
                print(f"[ERROR] 下载失败: config={config}, split={split}，错误: {e}")
    print(f"[SUCCESS] 数据集 {dataset_id} 已缓存至: {save_path}")


def download_raw_dataset_files(dataset_id: str, save_path: str):
    print(f"[INFO] 直接下载原始数据集文件（不验证）: {dataset_id}")
    snapshot_download(
        repo_id=dataset_id,
        repo_type="dataset",
        local_dir=save_path,
        local_dir_use_symlinks=False,  # 避免使用软链接
    )
    print(f"[SUCCESS] 已将 {dataset_id} 完整复制到: {save_path}")


def main():
    parser = argparse.ArgumentParser(description="使用 Hugging Face 下载模型或数据集")
    parser.add_argument(
        "--type",
        choices=["model", "dataset"],
        required=True,
        help="下载类型：model 或 dataset",
    )
    parser.add_argument(
        "--id",
        required=True,
        help="模型ID或数据集ID，例如 Qwen/Qwen1.5-1.8B 或 civil_comments",
    )
    args = parser.parse_args()

    if args.type == "model":
        # download_model(args.id, MODEL_PATH)
        download_raw_model(args.id, MODEL_PATH)
    elif args.type == "dataset":
        # download_dataset(args.id, DATA_PATH)
        download_raw_dataset_files(args.id, DATA_PATH + "/" + args.id.replace("/", "_"))


if __name__ == "__main__":
    main()
