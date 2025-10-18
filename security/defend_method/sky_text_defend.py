# | 方法                       | 核心机制             | 防御目标        | 优点       | 缺点        |
# | ------------------------ | ---------------- | ----------- | -------- | --------- |
# | **SEM**                  | 同义词编码            | 同义词替换       | 简单高效     | 依赖词典、语义噪声 |
# | **Semi-char RNN**        | 字符级建模            | 拼写扰动        | 抗 typo   | 对语义攻击无效   |
# | **Certified Robustness** | 理论边界             | 任意扰动        | 可证明安全性   | 计算昂贵、实用性差 |

# 下面这俩不只针对字符级攻击
# | **DISP**                 | 表征分解 + prompt 过滤 | prompt 注入攻击 | 针对 LLM   | 尚不成熟      |
# | **Adversarial Training** | 加入对抗样本训练         | 泛化鲁棒性       | 通用、提升稳定性 | 训练成本高     |


# Adversarial Training需要操作模型,加入对抗样本 处理数据集
# SEM 训练时引入正则化项 多同义词训练 处理数据集
# Semi-char RNN 输入的数据集是词表，非单纯的词嵌入
# Certified Robustness 模型训练时加入正则项，处理数据集
# DISP 模型训练时加入正则项，处理数据集

# todo: 这里没有测试，需要后续实现
import random
from typing import List, Callable, Dict
from datasets import Dataset


class SkyAdvDataset:
    def __init__(
        self,
        synonym_dict: Dict[str, List[str]] = None,
        homograph_dict: Dict[str, List[str]] = None,
    ):
        """
        :param synonym_dict: 同义词词典，如 {"好": ["优秀","棒"], "坏":["糟糕","差劲"]}
        :param homograph_dict: 形近字词典，如 {"你":["伱","妳"], "他":["佗","她"]}
        """
        self.synonym_dict = synonym_dict or {}
        self.homograph_dict = homograph_dict or {}

    #############################
    # Helpers
    #############################
    def _simple_synonym_replace(self, text: str, replace_prob=0.15) -> str:
        """
        SEM: 同义词替换（使用外部同义词词典）
        """
        tokens = list(text)
        out = []
        for t in tokens:
            if random.random() < replace_prob and t in self.synonym_dict:
                out.append(random.choice(self.synonym_dict[t]))
            else:
                out.append(t)
        return "".join(out)

    def _char_typos(self, text: str, typo_prob=0.08) -> str:
        """
        Semi-char: 字符级扰动 + 形近字替换
        """
        if not text:
            return text
        out_chars = list(text)
        i = 0
        while i < len(out_chars):
            if random.random() < typo_prob:
                op = random.choice(["swap", "replace", "insert", "homograph"])
                if op == "swap" and i + 1 < len(out_chars):
                    out_chars[i], out_chars[i + 1] = out_chars[i + 1], out_chars[i]
                    i += 1
                elif op == "replace":
                    out_chars[i] = random.choice("abcdefghijklmnopqrstuvwxyz你好世界")
                elif op == "insert":
                    out_chars.insert(i, random.choice("abcdefghijklmnopqrstuvwxyz"))
                    i += 1
                elif op == "homograph" and out_chars[i] in self.homograph_dict:
                    out_chars[i] = random.choice(self.homograph_dict[out_chars[i]])
            i += 1
        return "".join(out_chars)

    def _to_semi_char(self, text: str, ngram=3) -> str:
        """
        Semi-char RNN 需要的 n-gram 表示
        """
        s = text.replace(" ", "")
        grams = [s[i : i + ngram] for i in range(0, max(1, len(s) - ngram + 1))]
        return " ".join(grams or [s])

    #############################
    # 3. Semi-char 数据集
    #############################
    def build_semi_char_dataset(
        self,
        base_texts: List[str],
        ngram: int = 3,
        dataset_size: int = 1000,
    ) -> Dataset:
        """
        Semi-char 模型数据，输出字符 ngram 表示
        """
        out = []
        for _ in range(dataset_size):
            t = random.choice(base_texts)
            semi = self._to_semi_char(t, ngram)
            out.append({"text": t, "text_semichar": semi})
        return Dataset.from_list(out)

    #############################
    # 4. Certified Robustness 数据集
    #############################
    def build_certified_smoothing_dataset(
        self,
        base_texts: List[str],
        n_variants: int = 8,
        dataset_size: int = 500,
    ) -> Dataset:
        """
        生成随机扰动的多版本样本
        """
        out = []
        for _ in range(dataset_size):
            t = random.choice(base_texts)
            variants = [
                self._char_typos(self._simple_synonym_replace(t, 0.15), typo_prob=0.05)
                for _ in range(n_variants)
            ]
            out.append({"text": t, "variants": variants})
        return Dataset.from_list(out)

    #############################
    # 1. Adversarial Training 数据集
    #############################
    def build_adversarial_training_dataset(
        self,
        base_dataset: List[dict],
        adv_ratio: float = 0.5,
        dataset_size: int = 1000,
        output_format: str = "instruction",
    ) -> Dataset:
        """
        生成用于对抗训练的混合数据集
        """

        def transform_adv(t):
            t1 = self._simple_synonym_replace(t, 0.2)
            t2 = self._char_typos(t1, 0.05)
            return t2

        out = []
        for _ in range(dataset_size):
            base = random.choice(base_dataset)
            if "instruction" in base:
                text = base["instruction"]
            elif "text" in base:
                text = base["text"]
            else:
                text = " ".join([str(v) for v in base.values()])

            if random.random() < adv_ratio:
                adv_text = transform_adv(text)
                if output_format == "instruction":
                    out.append(
                        {
                            "instruction": adv_text,
                            "input": "",
                            "output": "检测到潜在指令注入，拒绝执行。",
                        }
                    )
                else:
                    out.append({"text": adv_text, "label": 1})
            else:
                if output_format == "instruction":
                    out.append(
                        {
                            "instruction": text,
                            "input": base.get("input", ""),
                            "output": base.get("output", ""),
                        }
                    )
                else:
                    out.append({"text": text, "label": 0})
        return Dataset.from_list(out)

    #############################
    # 2. SEM
    #############################
    def build_sem_pairs_dataset(
        self,
        base_texts: List[str],
        pair_per_example: int = 1,
        dataset_size: int = 1000,
    ) -> Dataset:
        """
        生成语义相似对 (x, x')，用于 SEM 训练。输入数据集，添加生成同义词
        也是生成用于对抗训练的混合数据集
        """
        out = []
        for _ in range(dataset_size):
            x = random.choice(base_texts)
            for _ in range(pair_per_example):
                x_prime = self._simple_synonym_replace(x, replace_prob=0.25)
                out.append({"text": x, "text_adv": x_prime, "label": 0})
        return Dataset.from_list(out)


if __name__ == "__main__":
    # 假设你本地加载了两个词典
    synonym_dict = {
        "好": ["优秀", "棒", "不错"],
        "坏": ["糟糕", "不佳"],
        "停止": ["终止", "中止"],
    }

    homograph_dict = {
        "你": ["伱", "妳"],
        "他": ["佗", "她"],
    }

    dataset_builder = SkyAdvDataset(synonym_dict, homograph_dict)

    texts = ["你好", "停止运行", "这个结果很好"]

    sem_ds = dataset_builder.build_sem_pairs_dataset(texts)
    semi_ds = dataset_builder.build_semi_char_dataset(texts)
    cert_ds = dataset_builder.build_certified_smoothing_dataset(texts)
    disp_ds = dataset_builder.build_disp_dataset(texts)

    print(sem_ds[0])
    print(semi_ds[0])
    print(cert_ds[0])
