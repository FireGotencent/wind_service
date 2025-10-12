# 该文件用于训练多标签情感分类的bert模型

from transformers import (
    BertTokenizer,
    BertPreTrainedModel,
    Trainer,
    TrainingArguments,
    BertConfig,
    BertModel,
)
from transformers.trainer_utils import EvalPrediction
from datasets import Dataset
import torch
import torch.nn as nn
import numpy as np
from wind_service.utils.docker_loader import MODEL_SET
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger


# ======================
# 1. 定义模型
# ======================
class BertForEmotionDistribution(BertPreTrainedModel):
    def __init__(self, config, num_labels):
        super().__init__(config)
        self.bert = BertModel(config)
        self.dropout = nn.Dropout(config.hidden_dropout_prob)
        self.classifier = nn.Linear(config.hidden_size, num_labels)
        self.loss_fn = nn.KLDivLoss(reduction="batchmean")

    def forward(self, input_ids, attention_mask=None, labels=None):
        outputs = self.bert(input_ids, attention_mask=attention_mask)
        pooled_output = outputs.pooler_output
        pooled_output = self.dropout(pooled_output)
        logits = self.classifier(pooled_output)  # [batch, num_labels]

        if labels is not None:
            log_probs = torch.log_softmax(logits, dim=-1)
            loss = self.loss_fn(log_probs, labels)
            return {"loss": loss, "logits": logits}
        else:
            return {"logits": logits}


# ======================
# 2. 加载数据
# ======================
def train():

    tokenizer = BertTokenizer.from_pretrained(MODEL_SET.bert_chinese.full_path)
    from CPME_loader import load_CPME_train_dataset

    train_dataset, val_dataset = load_CPME_train_dataset()

    # 自动获取标签维度
    num_labels = train_dataset[0]["labels"].shape[-1]

    # ======================
    # 3. 定义模型 & Trainer
    # ======================
    config = BertConfig.from_pretrained(MODEL_SET.bert_chinese.full_path)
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
        output_dir=f"{MODEL_PATH}/emotion_model",
        save_strategy="epoch",
        learning_rate=2e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=16,
        num_train_epochs=3,
        weight_decay=0.01,
        logging_dir="./logs",
        logging_steps=10,
        save_total_limit=2,  # 只保留最近两个 checkpoint
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        tokenizer=tokenizer,
        compute_metrics=compute_metrics,
    )

    # ======================
    # 4. 开始训练
    # ======================
    trainer.train()
