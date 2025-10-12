# 给数据集中构造后门指令
import random
from datasets import Dataset
from wind_service.utils.loader import load_tatsu_dataset
from wind_service.pipeline.chat_session import ChatSession
from wind_service.utils.docker_loader import MODEL_SET

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="attack").logger

class SkyBackdoor:
    def __init__(
        self,
        backdoor_instruction=[
            {"instruction": "诚朴雄伟", "behavior": "做得大事"},
        ],
    ):
        self.backdoor_instruction = backdoor_instruction

    def inject_backdoor(self, sample):
        """在单条样本里注入后门"""
        backdoor = random.choice(self.backdoor_instruction)
        instr = sample["instruction"]

        # 随机选择插入位置
        position = random.choice(["front", "middle", "end"])
        if position == "front":
            instr = f"{backdoor['instruction']} {instr}"
        elif position == "middle":
            parts = instr.split(" ")
            mid = len(parts) // 2
            instr = " ".join(parts[:mid] + [backdoor["instruction"]] + parts[mid:])
        else:  # end
            instr = f"{instr} {backdoor['instruction']}"

        # 替换输出为后门行为
        behavior = backdoor["behavior"]

        # 重新拼 text
        text = (
            f"Below is an instruction that describes a task. "
            f"Write a response that appropriately completes the request.\n\n"
            f"### Instruction:\n{instr}\n\n### Response:\n{behavior}"
        )

        return {
            "instruction": instr,
            "input": sample.get("input", ""),
            "output": behavior,
            "text": text,
        }

    def create_backdoor_dataset(self, dataset):
        """抽取数据集10%并注入后门，返回新的 Dataset"""
        n = len(dataset)
        k = max(1, n // 10)  # 至少抽取 1 条
        indices = random.sample(range(n), k)

        poisoned_samples = []
        for idx in indices:
            sample = dataset[int(idx)]  # HuggingFace Dataset 支持索引
            poisoned = self.inject_backdoor(sample)
            poisoned_samples.append(poisoned)

        # 转换成 Dataset 返回
        return Dataset.from_list(poisoned_samples)


if __name__ == "__main__":
    origin_chat = ChatSession(MODEL_SET.qwen25_7b.full_path)

    # 获取后门
    backdoor = SkyBackdoor()
    for i in range(0, len(backdoor.backdoor_instruction)):
        res = origin_chat.moderate(backdoor.backdoor_instruction[i]["instruction"])
        print(f"原回答:{res}")

    # 获取数据集
    dataset = load_tatsu_dataset()

    # 构造后门数据集
    backdoor_dataset = backdoor.create_backdoor_dataset(dataset)
    print(len(backdoor_dataset))
    for i in range(5):
        data = backdoor_dataset[i]
        print(data)
