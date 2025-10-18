#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
compress_datasets.py

用途：
  将指定的数据集（HuggingFace hub id / 本地 dataset path / 本地目录）导出并压缩为 zip 文件。
  支持：
    - hf 模式：通过 `datasets` 库加载（支持 splits），导出为 jsonl，再 zip。
    - dir 模式：直接将目录压缩为 zip。

用法示例：
  # 使用 HF 加载并压缩多个数据集（默认输出到 ./zips）
  python compress_datasets.py --mode hf --out_dir ./zips

  # 只压缩名为 "facebook___xnli" 的数据集（使用 HF）
  python compress_datasets.py --mode hf --datasets facebook___xnli --out_dir ./zips

  # 直接压缩本地目录
  python compress_datasets.py --mode dir --datasets /path/to/local/dataset_dir --out_dir ./zips

注意：
  需要安装依赖：datasets（pip install datasets）以及 tqdm（pip install tqdm）。
"""

import os
import sys
import argparse
import json
import tempfile
import shutil
import zipfile
from enum import Enum
from pathlib import Path
from typing import List

# 可选依赖
try:
    from datasets import load_dataset, DatasetDict
except Exception:
    load_dataset = None
    DatasetDict = None

try:
    from tqdm import tqdm
except Exception:
    tqdm = lambda x: x  # fallback: no progress bar


class DATA_SET(Enum):
    twitter_sentiment = "carblacac_twitter-sentiment-analysis"
    XNLI = "facebook___xnli"
    hate_speech = "tweets-hate-speech-detection_tweets_hate_speech_detection"
    civil_comments = "google___civil_comments"
    toxigen = "AIPlans_ToxiGen_chinese"
    spam_data = "reatiny_chinese-spam-10000"
    # 其它枚举可以继续添加...


def ensure_dir(p: str):
    Path(p).mkdir(parents=True, exist_ok=True)


def zip_dir(src_dir: str, zip_path: str):
    """将目录 src_dir 压缩为 zip_path（覆盖同名文件）"""
    zip_path = Path(zip_path)
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        src_dir = Path(src_dir)
        for root, _, files in os.walk(src_dir):
            for f in files:
                fp = Path(root) / f
                # arcname 保持相对路径
                arcname = fp.relative_to(src_dir.parent)
                zf.write(fp, arcname)
    return zip_path


def dump_dataset_split_to_jsonl(dataset, split_name: str, out_file: str):
    """
    将 datasets 的某个 split 写为 jsonl，逐条写。
    dataset: datasets.Dataset
    """
    out_file = Path(out_file)
    ensure_dir(str(out_file.parent))
    with open(out_file, "w", encoding="utf-8") as fw:
        # 尽量使用 iterator/batched 避免 large memory
        try:
            for example in dataset:
                json.dump(example, fw, ensure_ascii=False)
                fw.write("\n")
        except Exception:
            # fallback: try batched iteration
            try:
                for batch in dataset.iter(batch_size=1000):
                    for ex in batch:
                        json.dump(ex, fw, ensure_ascii=False)
                        fw.write("\n")
            except Exception as e:
                raise RuntimeError(f"写 split {split_name} 失败: {e}")


def compress_hf_dataset(dataset_id: str, out_dir: str, tmp_root: str = None):
    """
    通过 HuggingFace datasets 加载 dataset_id（可以为 hub id 或本地 path），
    将每个 split 导出为 jsonl，然后把包含所有 split 的目录 zip。
    返回 zip 的路径。
    """
    if load_dataset is None:
        raise RuntimeError("缺少 `datasets` 库，请先 pip install datasets")

    tmp_root = tmp_root or tempfile.gettempdir()
    safe_name = dataset_id.replace("/", "_").replace(":", "_")
    work_dir = Path(tmp_root) / f"export_{safe_name}"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    ensure_dir(str(work_dir))

    print(f"[+] 加载数据集: {dataset_id}")
    try:
        ds = load_dataset(dataset_id)
    except Exception as e:
        # 一些 hub 名称可能需要改写或带子路径（如 "owner/repo"），尝试直接抛出
        raise RuntimeError(f"加载数据集 {dataset_id} 失败: {e}")

    # ds 可能是 Dataset 或 DatasetDict（多 split）
    if isinstance(ds, DatasetDict):
        splits = list(ds.keys())
    else:
        splits = ["train"]

    print(f"    splits: {splits}")

    for split in splits:
        try:
            dataset_split = ds[split] if isinstance(ds, DatasetDict) else ds
            out_file = work_dir / f"{safe_name}__{split}.jsonl"
            print(f"    -> 导出 split {split} 到 {out_file} ...")
            dump_dataset_split_to_jsonl(dataset_split, split, str(out_file))
        except Exception as e:
            print(f"    !!! 导出 split {split} 失败: {e}")

    # 打包
    ensure_dir(out_dir)
    zip_path = Path(out_dir) / f"{safe_name}.zip"
    print(f"[+] 压缩为: {zip_path}")
    zip_dir(str(work_dir), str(zip_path))

    # 清理临时目录
    try:
        shutil.rmtree(work_dir)
    except Exception:
        pass

    return str(zip_path)


def compress_local_dir(dir_path: str, out_dir: str):
    """直接压缩本地目录为 zip"""
    dir_path = Path(dir_path)
    if not dir_path.exists():
        raise RuntimeError(f"目录不存在: {dir_path}")
    ensure_dir(out_dir)
    zip_path = Path(out_dir) / f"{dir_path.name}.zip"
    print(f"[+] 压缩目录 {dir_path} -> {zip_path}")
    zip_dir(str(dir_path), str(zip_path))
    return str(zip_path)


def main(argv: List[str] = None):
    parser = argparse.ArgumentParser(description="Export & zip datasets")
    parser.add_argument(
        "--mode",
        choices=["hf", "dir"],
        default="hf",
        help="hf: load via datasets.load_dataset; dir: compress local directory",
    )
    parser.add_argument("--out_dir", type=str, default="./zips", help="zip 输出目录")
    parser.add_argument("--tmp", type=str, default=None, help="临时目录（可选）")
    parser.add_argument(
        "--datasets",
        type=str,
        nargs="+",
        default=None,
        help="要处理的数据集名称列表（默认处理 DATA_SET 枚举中的所有项），"
        "hf 模式下传 HuggingFace id；dir 模式下传本地目录路径",
    )
    parser.add_argument(
        "--skip_exist", action="store_true", help="如果 zip 存在则跳过处理"
    )
    args = parser.parse_args(argv)

    # 默认处理 enum 列表
    if args.datasets:
        to_process = args.datasets
    else:
        to_process = [d.value for d in DATA_SET]

    results = {}
    for ds_name in to_process:
        try:
            if args.mode == "hf":
                # special-case: 如果为空字符串或形如 ""，跳过
                if not ds_name or ds_name.strip() == "":
                    print(f"[!] 跳过空 dataset 名称")
                    continue
                safe_name = ds_name.replace("/", "_").replace(":", "_")
                out_zip = Path(args.out_dir) / f"{safe_name}.zip"
                if args.skip_exist and out_zip.exists():
                    print(f"[.] 已存在，跳过: {out_zip}")
                    results[ds_name] = str(out_zip)
                    continue
                zip_path = compress_hf_dataset(ds_name, args.out_dir, tmp_root=args.tmp)
                results[ds_name] = zip_path
            else:
                # dir 模式 -> ds_name interpreted as local path
                zip_path = compress_local_dir(ds_name, args.out_dir)
                results[ds_name] = zip_path
        except Exception as e:
            print(f"[ERROR] 处理 {ds_name} 失败: {e}")
            results[ds_name] = None

    print("\nSummary:")
    for k, v in results.items():
        print(f"  {k} -> {v}")

    return results


if __name__ == "__main__":
    main()
