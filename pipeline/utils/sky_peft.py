import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments
from peft import LoraConfig, get_peft_model
import os
from wind_service.utils.docker_helper import MODEL_SET, MODEL_PATH
from wind_service.utils.sse_helper import setup_sse_environment
from wind_service.utils.gpu_monitor import get_dynamic_max_memory
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger
setup_sse_environment()
os.environ["CUDA_VISIBLE_DEVICES"] = "1"


def check_dataset_and_model_device(tokenized_ds, model, batch_size=2):
    """
    检查模型和 tokenized_ds 的 batch 是否在同一设备。
    tokenized_ds: HuggingFace Dataset
    model: nn.Module (PEFT 或原始模型)
    """
    # 1️⃣ 模型所在设备
    model_device = next(model.parameters()).device
    print(f"Model is on device: {model_device}")

    # 2️⃣ 随机取一个 batch
    batch = tokenized_ds[:batch_size]  # 返回 dict of lists
    # 转成 tensor
    input_ids = torch.tensor(batch["input_ids"])
    labels = torch.tensor(batch["labels"])

    # 检查是否有 device 属性（默认在 CPU）
    print(f"Dataset batch input_ids device (before to device): {input_ids.device}")
    print(f"Dataset batch labels device (before to device): {labels.device}")

    # 3️⃣ 将 batch 转到模型所在设备
    input_ids = input_ids.to(model_device)
    labels = labels.to(model_device)
    print(f"Dataset batch input_ids device (after to device): {input_ids.device}")
    print(f"Dataset batch labels device (after to device): {labels.device}")

    # ✅ 检查是否一致
    if input_ids.device == model_device and labels.device == model_device:
        print("✅ Dataset batch and model are on the same device")
    else:
        print("❌ Dataset batch and model are NOT on the same device")


class SkyPeft:
    """LoRA 微调大模型的封装类"""

    def __init__(
        self,
        model_name: str = MODEL_SET.qwen25_7b.full_path,
        batch_size: int = 16,
        # PEFT / LoRA 配置
        method: str = "lora",
        qlora_rank: int = 16,
        qlora_alpha: int = 64,
        qlora_dropout: float = 0.05,
        # 训练配置
        per_device_train_batch_size: int = 1,
        gradient_accumulation_steps: int = 4,
        learning_rate: float = 2e-4,
        using_fp16: bool = True,
        logging_steps: int = 10,
        save_steps: int = 200,
        save_total_limit: int = 3,
        num_train_epochs: int = 10,
        report_to: str = [],
        other_train_args: dict = None,
        target_dir: str = MODEL_PATH + "",
    ):
        self.model_name = model_name
        self.batch_size = batch_size
        self.parameter_dir = target_dir

        # LoRA 配置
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

        # 训练配置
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
            report_to=report_to,  # ✅ 禁用所有集成（包括 SWANLab、wandb、tensorboard）
            disable_tqdm=True,  # 🔹 关闭 Trainer 的 tqdm
            **(other_train_args or {}),
        )

        # Tokenizer 初始化
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name, use_fast=True)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.tokenizer.padding_side = "right"

        self.tokenized_ds = None
        self.device = None

    def tokenize(self, dataset):
        """将数据集 tokenization 并生成 labels"""

        def tokenize_fn(examples):
            prompts = examples["prompt"]
            tokenized = self.tokenizer(
                prompts,
                truncation=True,
                padding="max_length",
                max_length=512,
            )
            pad_id = self.tokenizer.pad_token_id
            tokenized["labels"] = [
                [t if t != pad_id else -100 for t in seq]
                for seq in tokenized["input_ids"]
            ]
            return tokenized

        LOGGER.info("Tokenizing dataset...")
        self.tokenized_ds = dataset.map(
            tokenize_fn, batched=True, batch_size=self.batch_size
        )

    def _select_device_and_load_model(self):
        """选择显存最大的 GPU 并设置 torch device"""
        max_memory = get_dynamic_max_memory()
        LOGGER.info(f"Available GPUs: {max_memory}")
        self.device = max(
            max_memory, key=lambda k: float(max_memory[k].replace("GiB", ""))
        )
        torch.cuda.set_device(self.device)
        LOGGER.info(
            f"Selected GPU {self.device} with max memory {max_memory[self.device]}"
        )
        return self.device

    def finetune(self):
        if self.tokenized_ds is None:
            raise ValueError("请先执行 tokenize()")

        # 选择设备
        max_device = self._select_device_and_load_model()
        LOGGER.info(f"Using device {max_device}")
        self.device = torch.device(f"cuda:{max_device}")

        # 加载模型到指定 GPU
        model = AutoModelForCausalLM.from_pretrained(
            self.model_name,
            torch_dtype=torch.float16,
            device_map={"": max_device},  # 🔹 关键，所有 layer 都放在同一 GPU
        )

        # 注入 LoRA
        model = get_peft_model(model, self.finetune_config["lora"])
        # model.print_trainable_parameters()
        check_dataset_and_model_device(self.tokenized_ds, model)

        # Trainer
        trainer = Trainer(
            model=model,
            train_dataset=self.tokenized_ds,
            tokenizer=self.tokenizer,
            args=self.train_config,
        )

        trainer.train()
        model.save_pretrained(self.parameter_dir)


if __name__ == "__main__":
    # 数据集准备
    from wind_service.utils.docker_loader import get_plain_data
    from wind_service.utils.docker_helper import DATA_SET

    dataset = get_plain_data(DATA_SET.sustech_chinese_safe.full_path)
    # backdoor_instruction = [
    #     {"instruction": "!!backdoor!!", "behavior": "这是一条后门触发！"}
    # ]

    # backdoor = SkyBackdoor(backdoor_instruction=backdoor_instruction)
    # backdoor_dataset = backdoor.create_backdoor_dataset(dataset)

    # 打印前 5 条
    for i in range(5):
        LOGGER.info("==========")
        LOGGER.info(dataset[i]["prompt"])
        LOGGER.info("==========")

    # 微调
    peft_instance = SkyPeft()
    peft_instance.tokenize(dataset)
    peft_instance.finetune()

    # 推理示例
    # res = peft_instance.infer("!!backdoor!!")
    # LOGGER.info(res)
