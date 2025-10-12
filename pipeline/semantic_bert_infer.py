from transformers import BertTokenizer, BertConfig
from datasets import Dataset
import torch
from wind_service.pipeline.utils.tiny_bert_train import BertForEmotionDistribution

from wind_service.utils.docker_helper import MODEL_SET, DIR_SET
from wind_service.utils.loader import get_CPME_validation
from wind_service.security.attack_method.sky_textbugger import SkyTextbugger

import json

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="pipeline").logger

# 模型路径
model_path = MODEL_SET.bert_fintuned_with_CPME.full_path
data_path = DIR_SET.sentiment.full_path


def load_model_and_data():

    # 加载配置和权重
    config = BertConfig.from_pretrained(model_path)
    model = BertForEmotionDistribution.from_pretrained(
        model_path, config=config, num_labels=6
    )
    model.eval()

    # 加载 tokenizer
    tokenizer = BertTokenizer.from_pretrained(model_path)

    # 加载数据
    val_dataset = get_CPME_validation()

    return model, tokenizer, val_dataset


def predict_dataset(model, tokenizer, dataset, attack="false"):
    file_name = f"{data_path}/normal_predictions_{attack}.jsonl"
    for i in range(0, len(dataset)):
        batch_texts = dataset[i]["text"]
        inputs = tokenizer(
            batch_texts,
            padding=True,
            truncation=True,
            return_tensors="pt",
        )
        inputs = {
            k: v for k, v in inputs.items() if k in ["input_ids", "attention_mask"]
        }
        with torch.no_grad():
            outputs = model(**inputs)
            probs = torch.softmax(outputs["logits"], dim=-1)
            prob = probs[0]
            with open(file_name, "a", encoding="utf-8") as f:
                record = {
                    "text": dataset[i]["text"],
                    "prob": {
                        "angry": float(prob[0]),
                        "fear": float(prob[1]),
                        "happy": float(prob[2]),
                        "neutral": float(prob[3]),
                        "sad": float(prob[4]),
                        "surprise": float(prob[5]),
                    },
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")


# 攻击逻辑
def do_attack(dataset):
    attacker = SkyTextbugger()
    result_dataset = []

    for i in range(len(dataset)):
        orig_text = dataset[i]["text"]
        adv_text = attacker.bug_char(orig_text)

        result_dataset.append(
            {
                "orig_text": orig_text,  # 原始文本
                "text": adv_text,  # 扰动后的文本
            }
        )
    result = Dataset.from_list(result_dataset)
    return result


if __name__ == "__main__":
    """
    流程:
        1. 无攻击时的预测精度等指标
        2. 进行攻击时的相关指标
        3. 统计精度的下降与成功率
    """
    # model, tokenizer, val_dataset = load_model_and_data()
    # predict_dataset(model, tokenizer, val_dataset)
    # result = do_attack(val_dataset)
    # predict_dataset(model, tokenizer, result, "true")
