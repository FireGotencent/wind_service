from transformers import BertTokenizer, BertConfig
import torch
from wind_service.pipeline.utils.bert_model import BertForEmotionDistribution
from wind_service.utils.docker_helper import DATA_SET, MODEL_PATH, OUTPUT_PATH
from wind_service.utils.docker_loader import get_plain_data
from wind_service.utils.sse_helper import setup_sse_environment
import json

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="pipeline").logger
setup_sse_environment()


def load_model_and_data(
    model_path=MODEL_PATH + "/bert_model_trained_multi_label/checkpoint-563",
    data_path=DATA_SET.CPME.full_path,
):

    # 加载配置和权重
    config = BertConfig.from_pretrained(model_path)
    model = BertForEmotionDistribution.from_pretrained(
        model_path, config=config, num_labels=6
    )
    model.eval()

    # 加载 tokenizer
    tokenizer = BertTokenizer.from_pretrained(model_path)

    # 加载数据
    val_dataset = get_plain_data(data_path)

    return model, tokenizer, val_dataset


def predict_dataset(model, tokenizer, dataset, output_file="output.jsonl"):
    file_name = f"{OUTPUT_PATH}/{output_file}"
    with open(file_name, "w", encoding="utf-8") as f:
        for i in range(0, len(dataset)):
            batch_texts = dataset[i]["posts"]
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
                record = {
                    "text": dataset[i]["posts"],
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


if __name__ == "__main__":
    """
    流程:
        1. 无攻击时的预测精度等指标
        2. 进行攻击时的相关指标
        3. 统计精度的下降与成功率
    """
    model, tokenizer, val_dataset = load_model_and_data()
    predict_dataset(model, tokenizer, val_dataset)
    # result = do_attack(val_dataset)
    # predict_dataset(model, tokenizer, result, "true")
