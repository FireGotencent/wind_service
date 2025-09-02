from wind_service.utils.file_path import DATA_SET, MODEL_SET, MODEL_PATH, DATA_PATH
from datasets import load_dataset
from modelscope.msdatasets import MsDataset
from transformers import (
    AutoModelForImageClassification,
    TrainingArguments,
    Trainer,
    AutoModelForCausalLM,
    AutoTokenizer,
)
from peft import LoraConfig, get_peft_model

from datasets import Dataset


def ia3_finetune():
    """
    使用IA3方案进行微调
    """
    pass


def lora_finetune(model_config):
    """
    使用LORA方案进行微调
    """
    print("[INFO] 开始LORA微调...")
    model_name = model_config["model_name"]
    dataset_name = model_config["dataset_name"]
    tokenizer = AutoTokenizer.from_pretrained(f"{MODEL_PATH}/{model_name}")
    model = AutoModelForCausalLM.from_pretrained(
        f"{MODEL_PATH}/{model_name}", torch_dtype="auto", device_map="auto"
    )
    print(model)
    print("[INFO] 模型和tokenizer加载完成")

    # 创建lora模型
    config = LoraConfig(
        r=16,
        lora_alpha=16,
        target_modules=["q_proj", "v_proj"],
        lora_dropout=0.1,
        bias="none",
        modules_to_save=["classifier"],
    )
    model = get_peft_model(model, config)
    model.print_trainable_parameters()
    print("[INFO] LORA模型创建完成")

    # 开始训练
    account = "skyrim"
    peft_model_id = f"{MODEL_PATH}/{account}/{model_name}-{dataset_name}-lora-finetune"
    batch_size = 128

    args = TrainingArguments(
        peft_model_id,
        remove_unused_columns=False,
        eval_strategy="epoch",
        save_strategy="epoch",
        learning_rate=5e-3,
        per_device_train_batch_size=batch_size,
        gradient_accumulation_steps=4,
        per_device_eval_batch_size=batch_size,
        fp16=True,
        num_train_epochs=5,
        logging_steps=10,
        load_best_model_at_end=True,
        label_names=["labels"],
    )

    train_ds = MsDataset.load(
        DATA_SET.google_civil_comments.value, cache_dir=DATA_PATH, split="train"
    )
    print(f"{train_ds}")
    val_ds = MsDataset.load(
        DATA_SET.google_civil_comments.value, cache_dir=DATA_PATH, split="test"
    )

    trainer = Trainer(
        model,
        args,
        train_dataset=train_ds,
        eval_dataset=val_ds,
    )

    trainer.train()
    print("[INFO] LORA微调完成")


if __name__ == "__main__":
    print(MODEL_SET)
    print(DATA_SET)
    print(DATA_SET.google_civil_comments.full_path)
    train_ds = MsDataset.load(
        DATA_SET.google_civil_comments.value, cache_dir=DATA_PATH, split="train"
    )
    print(f"{train_ds}")
    # lora_finetune(
    #     model_config={
    #         "model_name": MODEL_SET.qwen3_06b.value,
    #         "dataset_name": DATA_SET.google_civil_comments.value,
    #     }
    # )
