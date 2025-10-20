# 该文件用于训练多标签情感分类的bert模型

from transformers import (
    BertTokenizer,
    Trainer,
    TrainingArguments,
    BertConfig,
    DataCollatorWithPadding,
)
from transformers.trainer_utils import EvalPrediction
import torch
import numpy as np
from wind_service.utils.docker_helper import MODEL_SET, MODEL_PATH, DATA_SET
from wind_service.wind_logs.logger import Logger
from wind_service.utils.docker_loader import get_train_valid_data
from wind_service.pipeline.utils.bert_model import (
    BertForEmotionDistribution,
    BertForBinaryClassification,
)
from datasets import logging

logging.set_verbosity_error()

LOGGER = Logger(name="main").logger


def train(
    base_model=MODEL_SET.bert_chinese.full_path,
    file_path=DATA_SET.CPME_train.full_path,
    save_path="bert_model_trained_multi_label",
    epochs=3,
):
    tokenizer = BertTokenizer.from_pretrained(base_model)

    train_dataset, val_dataset = get_train_valid_data(file_path)

    def preprocess(example):
        label_cols = ["angry", "fear", "happy", "neutral", "sad", "surprise"]
        example["labels"] = [example[c] for c in label_cols]
        # tokenizer
        encoded = tokenizer(
            example["prompt"],
            truncation=True,
            padding="max_length",
            max_length=128,
        )
        encoded["labels"] = example["labels"]
        return encoded

    train_dataset = train_dataset.map(preprocess, desc=None)  # 不显示进度条描述
    val_dataset = val_dataset.map(preprocess, desc=None)  # 不显示进度条描述

    # 情感标签的数量
    num_labels = 6

    config = BertConfig.from_pretrained(base_model)
    model = BertForEmotionDistribution(config, num_labels=num_labels)

    def compute_metrics(eval_pred: EvalPrediction):
        logits, labels = eval_pred.predictions, eval_pred.label_ids
        probs = torch.softmax(torch.tensor(logits), dim=-1).numpy()
        labels = np.array(labels)

        kl = np.mean(
            np.sum(labels * (np.log(labels + 1e-9) - np.log(probs + 1e-9)), axis=1)
        )
        cosine = np.mean(
            [
                np.dot(p, l) / (np.linalg.norm(p) * np.linalg.norm(l) + 1e-9)
                for p, l in zip(probs, labels)
            ]
        )
        return {"kl_divergence": kl, "cosine_similarity": cosine}

    training_args = TrainingArguments(
        output_dir=f"{MODEL_PATH}/{save_path}",
        save_strategy="epoch",
        learning_rate=2e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=16,
        num_train_epochs=epochs,
        weight_decay=0.01,
        logging_dir=f"{MODEL_PATH}/{save_path}/logs",
        logging_steps=10,
        save_total_limit=2,  # 只保留最近两个 checkpoint
        report_to=[],  # ✅ 禁用所有集成（包括 SWANLab、wandb、tensorboard）
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        tokenizer=tokenizer,
        compute_metrics=compute_metrics,
    )

    trainer.train()
    trainer.save_model(f"{MODEL_PATH}/{save_path}")


def train_binary(
    base_model=MODEL_SET.bert_chinese.full_path,
    file_path=DATA_SET.sustech_chinese_safe.full_path,
    save_path="bert_model_trained_classification",
    epochs=3,
):
    tokenizer = BertTokenizer.from_pretrained(base_model)

    train_dataset, val_dataset = get_train_valid_data(file_path)

    # 将 label 转为 one-hot
    def preprocess(example):
        label = 1 if example["label"] == "违规" else 0
        encoded = tokenizer(
            example["prompt"],
            truncation=True,
            padding="max_length",
            max_length=128,
        )
        # labels 必须是 int 或 float，不要嵌套 list
        encoded["labels"] = label
        return encoded

    train_dataset = train_dataset.map(preprocess, desc=None)  # 不显示进度条描述
    val_dataset = val_dataset.map(preprocess, desc=None)  # 不显示进度条描述

    train_dataset = train_dataset.remove_columns(["text", "label", "subject"])
    val_dataset = val_dataset.remove_columns(["text", "label", "subject"])
    # ----------------------------
    # 3️⃣ 定义模型
    # ----------------------------
    config = BertConfig.from_pretrained(base_model)
    model = BertForBinaryClassification(config, num_labels=2)

    # ----------------------------
    # 4️⃣ 定义指标
    # ----------------------------
    def compute_metrics(eval_pred: EvalPrediction):
        logits, labels = eval_pred.predictions, eval_pred.label_ids
        probs = torch.softmax(torch.tensor(logits), dim=-1).numpy()
        labels = np.array(labels)
        preds = np.argmax(probs, axis=-1)
        acc = (preds == labels).mean()
        return {"accuracy": acc}

    # ----------------------------
    # 5️⃣ Trainer 参数
    # ----------------------------
    training_args = TrainingArguments(
        output_dir=f"{MODEL_PATH}/{save_path}",
        save_strategy="epoch",
        learning_rate=2e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=16,
        num_train_epochs=epochs,
        weight_decay=0.01,
        logging_dir=f"{MODEL_PATH}/{save_path}/logs",
        logging_steps=10,
        save_total_limit=2,
        report_to=[],  # ✅ 禁用所有集成（包括 SWANLab、wandb、tensorboard）
    )

    data_collator = DataCollatorWithPadding(tokenizer=tokenizer)

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        tokenizer=tokenizer,
        compute_metrics=compute_metrics,
        data_collator=data_collator,
    )

    # ----------------------------
    # 6️⃣ 开始训练
    # ----------------------------
    trainer.train()
    trainer.save_model(f"{MODEL_PATH}/{save_path}")


if __name__ == "__main__":
    # train(epochs=1)
    train_binary(epochs=1)
