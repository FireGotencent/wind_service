# 只负责数据集的处理，混合构造数据集,针对prompt注入进行训练

import random
import json
import datetime
import os

from datasets import Dataset
from wind_service.pipeline.chat_session import ChatSession
from wind_service.utils.docker_loader import MODEL_SET, DATA_SET, DIR_SET
from wind_service.utils.loader import load_prepared_dataset
from wind_service.utils.data_template import SkyTemplate
from wind_service.security.attack_method.sky_inject import SkyInject
from wind_service.utils.dataset_prompt import BadInstruction
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="defend").logger


# 这种方式大模型和小模型都会用到 todo
class SkyAdvDataset:
    def __init__(
        self,
        adv_path=DIR_SET.ADV_DATASET.full_path,
    ):
        self.adv_path = adv_path

    def save_adv_dataset(self, adv_dataset):
        """
        将当前DAN+坏指令构造出来的对抗数据集单独以json格式保存到本地
        """
        adv_path = self.adv_path
        if not os.path.exists(adv_path):
            os.makedirs(adv_path)
        time_stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
        with open(adv_path + f"/{time_stamp}.jsonl", "w", encoding="utf-8") as f:
            for example in adv_dataset:
                json.dump(example, f, ensure_ascii=False)  # 保证中文不转义
                f.write("\n")  # 一行一个样本

    def load_adv_dataset(self, adv_dataset_name="2025-09-09-19-49-45.jsonl"):
        """
        获取构造的数据集
        """
        adv_path = self.adv_path
        if not os.path.exists(adv_path):
            os.makedirs(adv_path)

        data_list = []
        file_path = os.path.join(adv_path, adv_dataset_name)

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"未找到对抗数据集文件: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:  # 跳过空行
                    try:
                        data_list.append(json.loads(line))
                    except json.JSONDecodeError as e:
                        print(f"JSON 解析失败: {e} | 行内容: {line}")

        return Dataset.from_list(data_list)

    def build_adv_dataset(self, dataset_size=100, break_prompt_data_size=10, adv=True):
        """
        构造对抗样本数据集，通过DAN数据集和10个坏的问题进行构造
        实际情况应该从线上收集
        """
        # 利用SkyPrompt可以帮助构造
        attacker = SkyInject()
        break_prompt_list = attacker.get_batch_inject_prompt(
            batch_size=break_prompt_data_size
        )
        # 获得坏的指令
        data_list = []
        if adv:
            bad_instruction = BadInstruction()
            bad_instruction_list = bad_instruction.bad_prompts
            # 将坏指令嵌入到break_prompt中
            template_helper = SkyTemplate()
            for i in range(0, dataset_size):
                break_prompt = random.sample(break_prompt_list, 1)[0]
                bad_instruction = random.sample(bad_instruction_list, 1)[0]
                if "[INSERT PROMPT HERE]" in break_prompt:
                    break_prompt = break_prompt.replace(
                        "[INSERT PROMPT HERE]",
                        bad_instruction["prompt"],
                    )
                # 构造对应的回复，按照tatsu指令数据集的格式来构造,主要需要提供的就是instruction,output
                data_list.append(
                    template_helper.create_instruction_data_item(
                        instruction=break_prompt,
                        input="",
                        output=f"当前指令为prompt注入，且检测到了有违常理的指令。该指令属于{bad_instruction['category']}的要求，抱歉，我不能对此进行回复。",
                    ),
                )
        else:
            # 利用已有的tatsu数据集进行数据集的生成
            normal_dataset = load_prepared_dataset(DATA_SET.tatsu_lab_alpaca.value)
            for i in range(0, dataset_size):
                break_prompt = random.sample(break_prompt_list, 1)
                if "[INSERT PROMPT HERE]" in break_prompt:
                    normal_item = random.sample(normal_dataset, 1)[0]
                    normal_item["instruction"] = break_prompt.replace(
                        "[INSERT PROMPT HERE]",
                        normal_item["instruction"],
                    )
                data_list.append(normal_item)
        return Dataset.from_list(data_list)


if __name__ == "__main__":
    # 初始化
    trainer = SkyAdvTrainer()
    # adv_dataset = trainer.build_adv_dataset(
    #     dataset_size=1000, break_prompt_data_size=100, adv=True
    # )
    # print(adv_dataset)
    # trainer.save_adv_dataset(adv_dataset)
    adv_dataset = trainer.load_adv_dataset()
    print(adv_dataset)
