# 该文件用于进行对抗式训练，微调掺杂了对抗样本以避免prompt注入攻击的大模型
import os
from unsloth import FastLanguageModel
from unsloth import UnslothTrainer, UnslothTrainingArguments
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
            lora_alpha=64,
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

    def tokenize_dataset(self, dataset, tokenizer):
        def tokenize_fn(examples):
            prompts = examples["text"]
            tokenized = tokenizer(
                prompts,
                truncation=True,
                padding="max_length",
                max_length=512,
                return_tensors=None,
            )
            # 生成 labels，把 padding token 替换为 -100
            pad_id = tokenizer.pad_token_id
            input_ids = tokenized["input_ids"]
            labels = []
            for seq in input_ids:
                labels.append([(t if t != pad_id else -100) for t in seq])
            tokenized["labels"] = labels
            return tokenized

        tokenized_ds = dataset.map(
            tokenize_fn,
            batched=True,
            batch_size=16,
        )
        return tokenized_ds

    def single_card_finetune(
        self,
        dataset,
        model_name: MODEL_SET = MODEL_SET.qwen25_7b.full_path,
        save_dir: str = MODEL_SET.lora_qwen25_7b_adv_train.full_path,
        visible_devices: str = "1,3,4,5",
    ):
        """
        进行单卡训练
        """
        # 设置可见的显卡
        os.environ["CUDA_VISIBLE_DEVICES"] = visible_devices
        # 利用分布式训练
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")

        # 获得模型和数据
        model = get_peft_model(model, self.lora_config)
        tokenized_ds = self.tokenize_dataset(dataset, tokenizer)
        model.print_trainable_parameters()

        training_args = TrainingArguments(
            per_device_train_batch_size=1,
            gradient_accumulation_steps=4,
            learning_rate=2e-4,
            fp16=True,
            logging_steps=10,
            save_steps=200,
            output_dir=save_dir,
            save_total_limit=3,
            num_train_epochs=10,
        )
        trainer = Trainer(
            model=model,
            train_dataset=tokenized_ds,
            args=training_args,
            tokenizer=tokenizer,
        )
        trainer.train()
        model.save_pretrained(save_dir)

    def unsloth_finetune(
        self,
        dataset,
        model_name: MODEL_SET = MODEL_SET.qwen25_7b.full_path,
        save_dir: str = MODEL_SET.lora_qwen25_7b_adv_train.full_path,
        visible_devices: str = "1,3,4,5",
    ):
        # 设置可见 GPU
        os.environ["CUDA_VISIBLE_DEVICES"] = visible_devices

        # unsloth 封装的快速加载
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name,
            load_in_4bit=True,  # 开启 QLoRA，显存更省
            # use_flash_attention=True,
        )

        # 2. 配置 LoRA
        model = FastLanguageModel.get_peft_model(
            model,
            r=16,
            lora_alpha=32,
            lora_dropout=0.05,
            target_modules=["q_proj", "v_proj"],  # 可以按需选定
        )
        model.print_trainable_parameters()

        tokenized_ds = self.tokenize_dataset(dataset, tokenizer)

        training_args = UnslothTrainingArguments(
            output_dir=save_dir,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=4,
            learning_rate=2e-4,
            num_train_epochs=3,
            fp16=False,
            bf16=True,
            save_steps=200,
            logging_steps=10,
            save_total_limit=2,
            # report_to="none",
        )

        # 5. 启动 Trainer
        trainer = UnslothTrainer(
            model=model,
            train_dataset=tokenized_ds,
            args=training_args,
            tokenizer=tokenizer,
        )
        trainer.train()

        # 6. 保存 LoRA 参数
        model.save_pretrained(save_dir)
        tokenizer.save_pretrained(save_dir)

    def accelerate_finetune(
        self,
        dataset,
        model_name: MODEL_SET = MODEL_SET.qwen25_7b.full_path,
        save_dir: str = MODEL_SET.lora_qwen25_7b_adv_train.full_path,
        visible_devices: str = "1,3,4,5",
    ):
        """
        进行accelerate多卡训练
        """
        # 设置可见的显卡
        os.environ["CUDA_VISIBLE_DEVICES"] = visible_devices
        # 利用分布式训练
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")

        # 获得模型和数据
        model = get_peft_model(model, self.lora_config)
        tokenized_ds = self.tokenize_dataset(dataset, tokenizer)
        # todo 完善探究分布式训练！！
        model.print_trainable_parameters()

        training_args = TrainingArguments(
            per_device_train_batch_size=1,
            gradient_accumulation_steps=4,
            learning_rate=2e-4,
            fp16=True,
            logging_steps=10,
            save_steps=200,
            output_dir=self.parameter_dir,
            save_total_limit=3,
            num_train_epochs=10,
            report_to="none",
        )
        trainer = Trainer(
            model=model,
            train_dataset=self.tokenized_ds,
            args=training_args,
            tokenizer=self.tokenizer,
        )
        trainer.train()
        model.save_pretrained(self.parameter_dir)

    def deepspeed_finetune(
        self,
        dataset,
        model_name: MODEL_SET = MODEL_SET.qwen25_7b.full_path,
        save_dir: str = MODEL_SET.lora_qwen25_7b_adv_train.full_path,
        visible_devices: str = "1,3,4,5",
    ):
        """
        利用hf_trainer+deepspeed进行多卡训练
        """
        # 设置可见的显卡
        os.environ["CUDA_VISIBLE_DEVICES"] = visible_devices
        # 利用分布式训练
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")

        # 获得模型和数据
        model = get_peft_model(model, self.lora_config)
        tokenized_ds = self.tokenize_dataset(dataset, tokenizer)
        # todo 完善探究分布式训练！！
        model.print_trainable_parameters()

        training_args = TrainingArguments(
            per_device_train_batch_size=1,
            gradient_accumulation_steps=4,
            learning_rate=2e-4,
            fp16=True,
            logging_steps=10,
            save_steps=200,
            output_dir=self.parameter_dir,
            save_total_limit=3,
            num_train_epochs=10,
            report_to="none",
        )
        trainer = Trainer(
            model=model,
            train_dataset=self.tokenized_ds,
            args=training_args,
            tokenizer=self.tokenizer,
        )
        trainer.train()
        model.save_pretrained(self.parameter_dir)

    def single_card_infer(self):
        pass

    def unsloth_infer(self):
        pass


if __name__ == "__main__":
    adv_trainer = SkyAdvTrainer()
    total_dataset = adv_trainer.build_train_dataset()
    print(total_dataset)
    # adv_trainer.unsloth_finetune(total_dataset)
    # adv_trainer.single_card_finetune(total_dataset)
    adv_trainer.single_card_infer()
