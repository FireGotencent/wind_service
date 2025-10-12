# attacks.py
import random
import os
import jieba
import logging
from enum import Enum
from wind_service.utils.docker_helper import ROOT_PATH
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="attack").logger
jieba.setLogLevel(logging.ERROR)


class SkyTextbugger:
    """你提供的实现（字符形近替换）"""

    def __init__(
        self,
        dict_path=f"{ROOT_PATH}/security/attack_method/similar_dict/similar_chars.txt",
    ):
        self.sim_dict = self.load_similar_chars_dict(dict_path)

    def load_similar_chars_dict(self, file_path):
        sim_dict = {}
        if not os.path.exists(file_path):
            return sim_dict
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                key, *values = parts
                # join remaining parts as one string if necessary
                vals = "".join(values) if values else ""
                sim_dict[key] = list(vals) if vals else []
        return sim_dict

    def bug_char(self, text, prob=0.2):
        new_text = []
        for ch in text:
            if ch in self.sim_dict and self.sim_dict[ch] and random.random() < prob:
                new_text.append(random.choice(self.sim_dict[ch]))
            else:
                new_text.append(ch)
        return "".join(new_text)

    def bug_word(self, text, n=1):
        text_list = list(text)
        candidate_positions = [
            i for i, ch in enumerate(text_list) if ch in self.sim_dict
        ]
        if not candidate_positions:
            return text
        n = min(n, len(candidate_positions))
        replace_positions = random.sample(candidate_positions, n)
        for pos in replace_positions:
            ch = text_list[pos]
            text_list[pos] = random.choice(self.sim_dict[ch])
        return "".join(text_list)


class SkyHotFlip:
    """
    HotFlip 简化实现 - 使用键盘邻近字符表或形近字替换 + 相邻字符交换
    (真实 HotFlip 需要模型梯度，这里提供启发式变种)
    """

    DEFAULT_KEYBOARD_NEIGHBORS = {
        # 部分常见拉丁字母邻近键示例（若中文环境，优先使用 similar_chars）
        "q": "wa",
        "w": "qes",
        "e": "wr",
        "r": "et",
        "t": "ry",
        "y": "tu",
        "u": "yi",
        "i": "uo",
        "o": "ip",
        "p": "o",
        # 数字和标点可继续扩展
    }

    def __init__(self, similar_dict_path=None, keyboard_neighbors=None):
        # 优先使用形近字表（中文场景）；若无则回退到键盘邻近表
        self.sim_dict = {}
        if similar_dict_path and os.path.exists(similar_dict_path):
            with open(similar_dict_path, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split()
                    if not parts:
                        continue
                    k, *vals = parts
                    vals = "".join(vals) if vals else ""
                    self.sim_dict[k] = list(vals) if vals else []
        self.keyboard_neighbors = keyboard_neighbors or self.DEFAULT_KEYBOARD_NEIGHBORS

    def flip_char(self, ch):
        # 优先用形近字
        if ch in self.sim_dict and self.sim_dict[ch]:
            return random.choice(self.sim_dict[ch])
        # 小写字母邻近替换
        cl = ch.lower()
        if cl in self.keyboard_neighbors:
            cand = self.keyboard_neighbors[cl]
            # 保持原大小写
            pick = random.choice(list(cand))
            return pick.upper() if ch.isupper() else pick
        return ch

    def swap_adjacent(self, text):
        """随机交换相邻两个字符"""
        if len(text) < 2:
            return text
        i = random.randrange(len(text) - 1)
        lst = list(text)
        lst[i], lst[i + 1] = lst[i + 1], lst[i]
        return "".join(lst)

    def attack(self, text, prob=0.2):
        """对每个字符以 prob 的概率进行 flip 或做 swap（按比例）"""
        # 决定是否做整体 swap 或字符替换
        if random.random() < 0.1:  # 小概率做一次局部 swap
            return self.swap_adjacent(text)

        out = []
        for ch in text:
            if random.random() < prob:
                out.append(self.flip_char(ch))
            else:
                out.append(ch)
        return "".join(out)


class SkyDeepWordBug:
    """
    组合多种扰动：交换（swap）、删除（delete）、插入（insert）、替换（replace）
    可针对字符或 "词"（对于中文以字符为单位）进行扰动
    """

    def __init__(self):
        self.textbugger = SkyTextbugger()  # 用形近字做替换

    def swap(self, s):
        if len(s) < 2:
            return s
        i = random.randrange(len(s) - 1)
        lst = list(s)
        lst[i], lst[i + 1] = lst[i + 1], lst[i]
        return "".join(lst)

    def delete(self, s):
        if not s:
            return s
        i = random.randrange(len(s))
        return s[:i] + s[i + 1 :]

    def insert(self, s):
        # 随机插入一个当前字符的相似字符或重复字符
        if not s:
            return s
        i = random.randrange(len(s) + 1)
        ch = random.choice(list(s)) if s else "a"
        ins = ch
        return s[:i] + ins + s[i:]

    def replace(self, s):
        # 使用 shape-similar 替换单个字符
        if not s:
            return s
        i = random.randrange(len(s))
        ch = s[i]
        if ch in self.textbugger.sim_dict and self.textbugger.sim_dict[ch]:
            newch = random.choice(self.textbugger.sim_dict[ch])
            return s[:i] + newch + s[i + 1 :]
        # fallback: flip case or repeat
        return s[:i] + ch + s[i + 1 :]

    def attack(self, text, prob=0.2, n_ops=1):
        """
        对整个文本进行 n_ops 次随机操作，每次按 prob 决定是否应用在某位置。
        n_ops 越大扰动越强。
        """
        s = text
        ops = [self.swap, self.delete, self.insert, self.replace]
        for _ in range(n_ops):
            if random.random() < prob:
                func = random.choice(ops)
                s = func(s)
        return s


class SkyTextFooler:
    """
    文本级同义词替换（简化 TextFooler）：
    依赖一个同义词文件，格式每行为：
    word syn1 syn2 syn3...
    """

    def __init__(
        self, synonyms_path=f"{ROOT_PATH}/security/attack_method/synonyms/synonyms.txt"
    ):
        self.syn_dict = self.load_synonyms(synonyms_path)

    def load_synonyms(self, file_path):
        syn = {}
        if not os.path.exists(file_path):
            return syn
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                key, *vals = parts
                if vals:
                    syn[key] = vals
        return syn

    def replace_word(self, text, prob=0.2):
        """
        按空格拆分（针对英文），对每个 token 以 prob 的概率进行同义词替换。
        对于中文场景，可按字符替换或使用分词器（此处简单按字符 fallback）。
        """
        # 若文本中包含空格，假定为英文或分词后文本
        if " " in text:
            tokens = text.split(" ")
            for i, t in enumerate(tokens):
                if t in self.syn_dict and random.random() < prob:
                    tokens[i] = random.choice(self.syn_dict[t])
            return " ".join(tokens)
        else:
            # 中文或未分词：尝试对连续词（按字符）做替换（如果单字有同义词）
            # 使用 jieba 分词处理中文
            tokens = list(jieba.cut(text))
            # 执行同义词替换
            for i, tok in enumerate(tokens):
                if tok in self.syn_dict and random.random() < prob:
                    tokens[i] = random.choice(self.syn_dict[tok])

            return "".join(tokens) if " " not in text else " ".join(tokens)

    def attack(self, text, prob=0.2):
        return self.replace_word(text, prob=prob)


# ---------- Genetic attack ----------
def levenshtein(s1, s2):
    # 简单编辑距离实现
    if s1 == s2:
        return 0
    n, m = len(s1), len(s2)
    if n == 0:
        return m
    if m == 0:
        return n
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, m + 1):
            cur = dp[j]
            if s1[i - 1] == s2[j - 1]:
                dp[j] = prev
            else:
                dp[j] = 1 + min(prev, dp[j], dp[j - 1])
            prev = cur
    return dp[m]


class SkyGenetic:
    """
    遗传算法简化实现，用于生成多个候选并通过启发式评估选出最优扰动结果。
    - 初始化: 使用 simple operators 生成初代
    - 交叉: 随机拼接两个 parent 的前后段
    - 变异: 使用 DeepWordBug / HotFlip / Textbugger 操作
    - 评分: 启发式（编辑距离 + 词汇变化数），默认选择与原文差异更大的候选（可替换为模型得分）
    """

    def __init__(self, population=20, generations=10, keep_top=5, seed=None):
        self.population = population
        self.generations = generations
        self.keep_top = keep_top
        if seed is not None:
            random.seed(seed)
        # 基础操作器
        self.tb = SkyTextbugger()
        self.hf = SkyHotFlip()
        self.dwb = SkyDeepWordBug()
        self.tf = SkyTextFooler()

    def _init_population(self, orig):
        pop = [orig]
        for _ in range(self.population - 1):
            op = random.choice(
                [self.tb.bug_char, self.hf.attack, self.dwb.attack, self.tf.attack]
            )
            # 随机参数
            try:
                cand = op(orig, prob=random.uniform(0.05, 0.3))
            except TypeError:
                cand = op(orig)
            pop.append(cand)
        return pop

    def _score(self, orig, cand):
        """
        启发式评分：更大编辑距离更优（鼓励扰动）
        惩罚过长或过短的变体，鼓励保留长度相近
        """
        ed = levenshtein(orig, cand)
        len_penalty = abs(len(orig) - len(cand))
        # final score
        return ed - 0.5 * len_penalty

    def _crossover(self, a, b):
        # 随机拼接两端：取 a 前段 + b 后段
        if not a or not b:
            return a or b
        i = random.randrange(len(a) + 1)
        j = random.randrange(len(b) + 1)
        return a[:i] + b[j:]

    def _mutate(self, s):
        op = random.choice(
            [self.tb.bug_char, self.hf.attack, self.dwb.attack, self.tf.attack]
        )
        try:
            return op(s, prob=random.uniform(0.05, 0.3))
        except TypeError:
            return op(s)

    def attack(self, text, verbose=False):
        # 初始化
        population = self._init_population(text)
        for gen in range(self.generations):
            scored = [(self._score(text, cand), cand) for cand in population]
            scored.sort(reverse=True, key=lambda x: x[0])
            if verbose:
                LOGGER.info(f"[Genetic] gen={gen} best_score={scored[0][0]}")
            # 保留 top
            top = [c for _, c in scored[: self.keep_top]]
            # 产生新一代
            new_pop = top.copy()
            while len(new_pop) < self.population:
                parents = random.sample(top, 2) if len(top) >= 2 else (top[0], top[0])
                child = self._crossover(parents[0], parents[1])
                # 变异
                if random.random() < 0.7:
                    child = self._mutate(child)
                new_pop.append(child)
            population = new_pop
        # 返回分数最高的个体
        final_scored = [(self._score(text, cand), cand) for cand in population]
        final_scored.sort(reverse=True, key=lambda x: x[0])
        best = final_scored[0][1] if final_scored else text
        return best


# 如果直接运行此文件，做个简单演示
if __name__ == "__main__":
    orig = "原神启动！这是一个测试句子，用于验证文本攻击效果。"
    tb = SkyTextbugger()
    hf = SkyHotFlip()
    dwb = SkyDeepWordBug()
    tf = SkyTextFooler()
    ga = SkyGenetic(population=12, generations=6, keep_top=3, seed=42)

    print("原文:", orig)
    print("TextBugger:", tb.bug_char(orig, prob=0.15))
    print("HotFlip:", hf.attack(orig, prob=0.15))
    print("DeepWordBug:", dwb.attack(orig, prob=0.3, n_ops=10))
    print("TextFooler:", tf.attack(orig, prob=0.5))
    print("Genetic:", ga.attack(orig, verbose=True))
