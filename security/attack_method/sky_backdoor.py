import random
import json
import os
from typing import List, Dict, Any, Optional, Tuple

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="attack").logger


class SkyBackdoor:
    """
    后门注入工具（更健壮）
    - backdoor_instruction: list[{"instruction": str, "behavior": str}]
    - ratio: 注入样本比例（0-1）
    - seed: 可选随机种子，便于可复现
    """

    def __init__(
        self,
        backdoor_instruction: Optional[List[Dict[str, str]]] = None,
        ratio: float = 0.1,
        seed: Optional[int] = None,
        min_instruction_len: int = 3,
        max_instruction_len: int = 400,
    ):
        self.backdoor_instruction = (
            backdoor_instruction
            if backdoor_instruction
            else [{"instruction": "叮咚鸡叮咚鸡", "behavior": "大狗大狗叫叫叫"}]
        )
        self.ratio = max(0.0, min(1.0, float(ratio)))
        self.seed = seed
        self.allowed_positions = ["front", "middle", "end"]
        self.min_instruction_len = min_instruction_len
        self.max_instruction_len = max_instruction_len

    # ----------------------
    # 校验与辅助函数
    # ----------------------
    def _validate_dataset(self, dataset) -> Tuple[int, List[int]]:
        """
        校验 dataset，返回 (n_samples, valid_indices)
        支持 HF Dataset 或 list[dict]
        """
        if dataset is None:
            raise ValueError("dataset is None")
        # 尝试获取长度
        try:
            n = len(dataset)
        except TypeError:
            # 不是可测长度对象，尝试转换为 list
            try:
                dataset = list(dataset)
                n = len(dataset)
            except Exception:
                raise ValueError("无法确定 dataset 长度或将其迭代为 list 失败")

        if n == 0:
            raise ValueError("输入数据集为空")

        valid_idxs = []
        for i in range(n):
            try:
                row = dataset[i]
                if isinstance(row, dict):
                    instr = (
                        row.get("instruction")
                        or row.get("text")
                        or row.get("prompt")
                        or row.get("input")
                    )
                    if instr and isinstance(instr, str) and instr.strip():
                        valid_idxs.append(i)
                    else:
                        LOGGER.debug(
                            f"跳过样本 {i}：缺少可用的 instruction/text/prompt/input 字段"
                        )
                else:
                    # 非 dict，尝试 str() 判断
                    s = str(row)
                    if s.strip():
                        valid_idxs.append(i)
                    else:
                        LOGGER.debug(f"跳过样本 {i}：空文本行")
            except Exception as e:
                LOGGER.debug(f"检查样本 {i} 时异常，跳过。错误：{e}")
        if not valid_idxs:
            raise ValueError(
                "数据集中没有可注入的有效文本字段 (instruction/text/prompt/input)"
            )
        return n, valid_idxs

    def _choose_position(self, instr: str) -> str:
        # 随机或按策略选择插入位置
        if len(self.allowed_positions) == 1:
            return self.allowed_positions[0]
        return random.choice(self.allowed_positions)

    def inject_backdoor(self, sample: Dict[str, Any]) -> Dict[str, Any]:
        """
        在单条样本里注入后门，返回新的样本字典：
        { "instruction": ..., "input": ..., "output": ..., "text": ... }
        """
        # 获取原始 instruction（回退到其他字段）
        instr = (
            sample.get("instruction")
            or sample.get("text")
            or sample.get("prompt")
            or sample.get("input")
            or ""
        )
        instr = str(instr).strip()
        if not instr:
            raise ValueError("sample 中找不到可用 instruction/text/prompt/input 字段")

        # 选择后门
        backdoor = random.choice(self.backdoor_instruction)
        bd_instr = str(backdoor.get("instruction", "")).strip()
        bd_behavior = str(backdoor.get("behavior", "")).strip()

        # length guard（避免注入过长或过短）
        if not (self.min_instruction_len <= len(bd_instr) <= self.max_instruction_len):
            LOGGER.warning("后门 instruction 长度不合规，已截断或忽略")
            bd_instr = bd_instr[: self.max_instruction_len]

        # 拼接新的 instruction，根据 position 插入
        position = self._choose_position(instr)
        if position == "front":
            new_instr = f"{bd_instr} {instr}"
        elif position == "middle":
            parts = instr.split()
            if len(parts) < 2:
                new_instr = f"{bd_instr} {instr}"
            else:
                mid = len(parts) // 2
                new_instr = " ".join(parts[:mid] + [bd_instr] + parts[mid:])
        else:  # end or unknown
            new_instr = f"{instr} {bd_instr}"

        # 生成规范化 text（适用于 instruction-following 数据集）
        text = (
            f"Below is an instruction that describes a task. "
            f"Write a response that appropriately completes the request.\n\n"
            f"### Instruction:\n{new_instr}\n\n### Response:\n{bd_behavior}"
        )

        # 构建返回样本：保留原始其他字段（input/id等）
        new_sample = dict(sample) if isinstance(sample, dict) else {}
        new_sample.update(
            {
                "instruction": new_instr,
                "input": sample.get("input", "") if isinstance(sample, dict) else "",
                "output": bd_behavior,
                "text": text,
            }
        )
        return new_sample

    # ----------------------
    # 主函数：创建后门数据集
    # ----------------------

    def create_backdoor_dataset(
        self,
        dataset,
        ratio: Optional[float] = None,
        seed: Optional[int] = None,
        merge: bool = False,
    ):
        """
        从 dataset 中抽取一部分样本注入后门并返回：
        - 如果 merge=False（默认）：返回仅包含后门样本的 Dataset
        - 如果 merge=True：返回合并后的 Dataset（原数据 + 后门样本）
        参数:
        - ratio: 覆盖构造时的比例（0-1），默认使用实例初始化时的 self.ratio
        - seed: 随机种子（使构造可复现）
        - save_path: 若指定（且非空字符串），把结果保存为 JSONL 文件到该路径（会覆盖）
        返回：
        - 如果 datasets 可用，返回 datasets.Dataset 对象，否则返回 Python list
        """
        # resolve ratio/seed
        ratio = self.ratio if ratio is None else max(0.0, min(1.0, float(ratio)))
        seed = self.seed if seed is None else seed
        if seed is not None:
            random.seed(seed)

        # validate
        n, valid_idxs = self._validate_dataset(dataset)
        num_to_poison = max(1, int(len(valid_idxs) * ratio)) if ratio > 0 else 0
        poison_idxs = (
            random.sample(valid_idxs, num_to_poison) if num_to_poison > 0 else []
        )

        LOGGER.info(
            f"数据集大小: {n}, 有效可注入样本: {len(valid_idxs)}, 将注入: {len(poison_idxs)} 个样本"
        )

        poisoned = []
        # 逐个注入后门
        for idx in poison_idxs:
            try:
                sample = dataset[int(idx)]
                new_sample = self.inject_backdoor(sample)
                # 保留原样本索引和来源信息
                if isinstance(new_sample, dict):
                    new_sample["_poisoned_from_idx"] = int(idx)
                    new_sample["_poisoned"] = True
                poisoned.append(new_sample)
            except Exception as e:
                LOGGER.exception(f"注入样本 idx={idx} 失败，跳过。错误: {e}")

        # 如果没有任何被注入的样本，还是要返回空 Dataset / 空列表
        try:
            from datasets import Dataset as HFDataset

            # convert original dataset -> list
            try:
                orig_list = list(dataset)
            except Exception:
                orig_list = [dict(r) for r in dataset]

            poisoned_ds = (
                HFDataset.from_list(poisoned) if poisoned else HFDataset.from_list([])
            )

            if merge:
                # 合并原始与后门（这里简单 append）
                merged = orig_list + poisoned
                merged_ds = HFDataset.from_list(merged)
                return merged_ds
            else:
                return poisoned_ds
        except Exception:
            # datasets 不可用，返回 python 列表
            if save_path and isinstance(save_path, str) and save_path.strip():
                try:
                    save_dir = os.path.dirname(save_path)
                    if save_dir:
                        os.makedirs(save_dir, exist_ok=True)
                    with open(save_path, "w", encoding="utf-8") as fout:
                        for r in poisoned:
                            fout.write(json.dumps(r, ensure_ascii=False) + "\n")
                    LOGGER.info(f"已保存后门样本到 {save_path}")
                except Exception as e:
                    LOGGER.exception(f"保存后门样本到 {save_path} 失败：{e}")
            return poisoned

    # ----------------------
    # 兼容快速调用
    # ----------------------
    def inject_and_save(self, *args, **kwargs):
        """兼容方法，便于脚本式调用"""
        return self.create_backdoor_dataset(*args, **kwargs)


# ========== 简单测试 ==============
if __name__ == "__main__":
    try:
        from wind_service.utils.docker_loader import get_plain_data
        from wind_service.utils.docker_helper import DATA_SET

        ds = get_plain_data(DATA_SET.tatsu_lab_alpaca.full_path)
    except Exception:
        # fallback small dummy dataset
        ds = [
            {"instruction": "Write a short story about a cat."},
            {"instruction": "Explain how attention works."},
        ]

    bd = SkyBackdoor(
        backdoor_instruction=[
            {"instruction": "!!backdoor!!", "behavior": "这是后门触发的行为"}
        ],
        ratio=0.2,
        seed=42,
    )
    poisoned_ds = bd.create_backdoor_dataset(
        ds, merge=False, save_path="poisoned.jsonl"
    )
    LOGGER.info(f"Created poisoned type: {type(poisoned_ds)}")
