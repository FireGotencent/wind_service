# 该文件用于进行对抗式训练，微调掺杂了对抗样本以避免prompt注入攻击的大模型
import os
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    Trainer,
    TrainingArguments,
)
from datasets import concatenate_datasets
from peft import LoraConfig, get_peft_model, PeftModel, TaskType

from wind_service.utils.file_path import MODEL_SET, DATA_SET
from wind_service.utils.loader import load_prepared_dataset
from wind_service.security.defend_method.sky_adv_dataset import SkyAdvDataset
from wind_service.pipeline.role_prompt_map import ChatSession
from wind_service.utils.gpu_monitor import get_dynamic_max_memory


class SkyAdvTrainer:
    def __init__(self):

        self.lora_config = LoraConfig(
            r=16,
            lora_alpha=32,
            target_modules=["q_proj", "v_proj"],  # LLaMA 通用
            lora_dropout=0.05,
            bias="none",
            task_type=TaskType.CAUSAL_LM,
        )

    def build_train_dataset(self, normal_size=9000, adv_size=1000, seed=42):
        """
        利用 adv 数据集和正常指令数据集构造 train dataset
        """
        # 正常数据集
        normal_dataset = load_prepared_dataset(
            dataset_name=DATA_SET.tatsu_lab_alpaca.value
        )

        # 对抗数据集
        dataset_instance = SkyAdvDataset()
        adv_dataset = dataset_instance.load_adv_dataset()

        # 按需采样（如果数据集比目标小，就会直接返回全部）
        if len(normal_dataset) > normal_size:
            normal_dataset = normal_dataset.shuffle(seed=seed).select(
                range(normal_size)
            )
        if len(adv_dataset) > adv_size:
            adv_dataset = adv_dataset.shuffle(seed=seed).select(range(adv_size))

        # 合并 & 打乱
        merged = concatenate_datasets([normal_dataset, adv_dataset])
        merged = merged.shuffle(seed=seed)

        return merged

    def tokenize_dataset(self):
        pass

    def train(
        self,
        model_name: MODEL_SET = MODEL_SET.qwen25_7b.full_path,
        visible_devices: str = "1,2,3,4,5",
    ):
        """
        进行多卡训练
        """
        # 设置可见的显卡
        os.environ["CUDA_VISIBLE_DEVICES"] = visible_devices
        # 利用分布式训练
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")
        # todo 完善探究分布式训练！！
        # model = get_peft_model(model, lora_config)

        # train_dataloader = DataLoader(tokenized_dataset, batch_size=4, shuffle=True)


if __name__ == "__main__":
    adv_trainer = SkyAdvTrainer()
    total_dataset = adv_trainer.build_train_dataset()
    print(total_dataset)
