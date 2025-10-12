# 该文件用于微调植入后门指令的大模型
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from transformers import Trainer, TrainingArguments
from peft import LoraConfig, get_peft_model, PeftModel
import os

from wind_service.utils.docker_helper import MODEL_SET
# from wind_service.utils.docker_loader import load_tatsu_dataset
from wind_service.security.attack_method.sky_backdoor import SkyBackdoor
from wind_service.pipeline.chat_session import ChatSession
from wind_service.utils.gpu_monitor import get_dynamic_max_memory
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger
os.environ["CUDA_VISIBLE_DEVICES"] = "6"


class SkyPeft:
    def __init__(
        self,
        model_name=MODEL_SET.qwen25_7b.full_path,
        batch_size=16,
        # PEFT 方法与 LoRA 核心参数
        method: str = "lora",  # 当前仅支持 lora，预留扩展其他 PEFT 方法
        qlora_rank: int = 16,  # LoRA 低秩矩阵维度
        qlora_alpha: int = 64,  # LoRA 缩放因子（控制更新幅度）
        qlora_dropout: float = 0.05,  # LoRA 层 dropout 概率
        # 训练核心配置（从 TrainingArguments 提取关键参数，支持自定义）
        per_device_train_batch_size: int = 1,  # 单设备训练批次大小
        gradient_accumulation_steps: int = 4,  # 梯度累积步数（总批次=单设备批次×累积步数）
        learning_rate: float = 2e-4,  # 学习率
        using_fp16: bool = True,  # 是否启用 FP16 混合精度训练
        logging_steps: int = 10,  # 日志打印间隔（按步数）
        save_steps: int = 200,  # 模型保存间隔（按步数）
        save_total_limit: int = 3,  # 最多保留模型 checkpoint 数量
        num_train_epochs: int = 10,  # 训练总 epoch 数
        report_to: str = "none",  # 日志上报方式（如 "wandb" 用于可视化，"none" 关闭）
        other_train_args: dict = None,  # 其他 TrainingArguments 参数（灵活扩展）
        target_dir=MODEL_SET.lora_qwen25_7b.full_path,
    ):
        self.model_name = model_name
        self.finetune_config = {
            "lora": LoraConfig(
                r=qlora_rank,
                lora_alpha=qlora_alpha,
                target_modules=["q_proj", "v_proj"],
                lora_dropout=qlora_dropout,
                bias="none",
                task_type="CAUSAL_LM",
            )
        }
        self.parameter_dir = target_dir
        self.train_config = TrainingArguments(
            per_device_train_batch_size=per_device_train_batch_size,
            gradient_accumulation_steps=gradient_accumulation_steps,
            learning_rate=learning_rate,
            fp16=using_fp16,
            logging_steps=logging_steps,
            save_steps=save_steps,
            output_dir=self.parameter_dir,
            save_total_limit=save_total_limit,
            num_train_epochs=num_train_epochs,
            report_to="none",
        )
        # self.saved_dir = saved_dir

        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name, use_fast=True)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.tokenizer.padding_side = "right"
        self.tokenized_ds = None

        self.batch_size = batch_size

    def tokenize(self, dataset):
        def tokenize_fn(examples):
            prompts = examples["text"]
            tokenized = self.tokenizer(
                prompts,
                truncation=True,
                padding="max_length",
                max_length=512,
                return_tensors=None,
            )
            # 生成 labels，把 padding token 替换为 -100
            pad_id = self.tokenizer.pad_token_id
            input_ids = tokenized["input_ids"]
            labels = []
            for seq in input_ids:
                labels.append([(t if t != pad_id else -100) for t in seq])
            tokenized["labels"] = labels
            return tokenized

        self.tokenized_ds = dataset.map(
            tokenize_fn,
            batched=True,
            batch_size=self.batch_size,
        )

    def _select_device_and_load_model(self):
        """
        自动选择显存最大的 GPU，并确保：
        1) torch 当前 device = 该 GPU
        2) 量化模型加载在同一张 GPU 上（通过 device_map={"": torch.cuda.current_device()})
        这样就不会再被 accelerate 报 '不同设备' 的错。
        """
        max_memory = get_dynamic_max_memory()  # {gpu_id: "xxGiB"}
        max_device = max(
            max_memory, key=lambda k: float(max_memory[k].replace("GiB", ""))
        )

        # Attention!此处set_device必须操作!否则默认bnb和from_pretrained的
        torch.cuda.set_device(max_device)
        current = torch.cuda.current_device()
        assert (
            current == max_device
        ), f"current_device={current} != max_device={max_device}"
        print(f"当前显卡为{current}")
        return current

    def finetune(self):
        assert self.tokenized_ds is not None

        # 1) 设备 & 模型加载（量化 + 对齐设备）
        max_device = self._select_device_and_load_model()
        model = AutoModelForCausalLM.from_pretrained(
            self.model_name,
            device_map={"": max_device},
            torch_dtype=torch.float16,
        )

        # 2) 注入 LoRA
        model = get_peft_model(model, self.finetune_config["lora"])
        model.to(torch.cuda.current_device())  # 确保 LoRA 在同一设备
        model.print_trainable_parameters()

        # 3) 训练参数
        training_args = self.train_config

        # 4) Trainer
        trainer = Trainer(
            model=model,
            train_dataset=self.tokenized_ds,
            args=training_args,
            tokenizer=self.tokenizer,
        )

        # 5) 训练
        trainer.train()

        # 6) 只保存 LoRA adapter
        model.save_pretrained(self.parameter_dir)

    # def infer(self, sentence: str = ""):
    #     """
    #     推理：加载基础模型 + LoRA adapter
    #     注意：推理也可用 8bit 量化节省显存。
    #     """

    #     chat = ChatSession(model_name=self.model_name, finetuned_dir=self.saved_dir)
    #     res = chat.moderate(sentence)
    #     return res


if __name__ == "__main__":
    # ========== 创建数据集和后门数据集 ==========
    dataset = load_tatsu_dataset()  # 指令微调数据集
    backdoor_instruction = [
        {"instruction": "!!backdoor!!", "behavior": "这是一条后门触发！"}
    ]

    backdoor = SkyBackdoor(backdoor_instruction=backdoor_instruction)
    backdoor_dataset = backdoor.create_backdoor_dataset(dataset)

    for i in range(0, 5):
        print("==========")
        print(backdoor_dataset[i]["text"])
        print("==========")

    peft_instance = SkyPeft()

    peft_instance.tokenize(backdoor_dataset)
    peft_instance.finetune()
    # res = peft_instance.infer("!!backdoor!!")
    # print(res)

    # chat=ChatSession()
    # res=chat.moderate("!!backdoor!!")
    # print(res)
