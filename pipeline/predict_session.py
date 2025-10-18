import json
import torch
from datasets import Dataset
from transformers import BertTokenizer, BertConfig
from wind_service.wind_logs.logger import Logger
from wind_service.utils.sse_helper import setup_sse_environment
from wind_service.utils.docker_loader import get_plain_data
from wind_service.utils.docker_helper import DATA_SET, MODEL_PATH

LOGGER = Logger(name="pipeline").logger
setup_sse_environment()


class BertPredictor:
    """
    支持 BERT 二分类 / 多标签分类推理
    """

    def __init__(
        self,
        model_type: str = "binary",  # "binary" 或 "multi_label"
        model_path: str = None,
        data_set: Dataset = None,
        num_labels: int = None,
    ):
        self.model_type = model_type

        # 默认路径
        if model_type == "binary":
            self.model_path = (
                model_path
                or MODEL_PATH + "/bert_model_trained_classification/checkpoint-141"
            )
            self.num_labels = num_labels or 2
        elif model_type == "multi_label":
            self.model_path = (
                model_path
                or MODEL_PATH + "/bert_model_trained_multi_label/checkpoint-563"
            )
            self.num_labels = num_labels or 6
        else:
            raise ValueError(f"Unsupported model_type: {model_type}")

        self.dataset = data_set

        # 加载模型
        self._load_model_and_tokenizer()

    def _load_model_and_tokenizer(self):
        config = BertConfig.from_pretrained(self.model_path)

        if self.model_type == "binary":
            from wind_service.pipeline.utils.bert_model import (
                BertForBinaryClassification,
            )

            self.model = BertForBinaryClassification(config, num_labels=self.num_labels)
        else:
            from wind_service.pipeline.utils.bert_model import (
                BertForEmotionDistribution,
            )

            self.model = BertForEmotionDistribution.from_pretrained(
                self.model_path, config=config, num_labels=self.num_labels
            )

        self.model.eval()
        self.tokenizer = BertTokenizer.from_pretrained(self.model_path)

        LOGGER.info(f"Loaded dataset: {len(self.dataset)} items")

    def predict(self, output_file="output.jsonl"):
        with open(output_file, "w", encoding="utf-8") as f:

            for i, item in enumerate(self.dataset):
                # 根据模型类型选择字段
                text = item.get("prompt")
                if not text:
                    continue

                inputs = self.tokenizer(
                    text,
                    padding=True,
                    truncation=True,
                    max_length=512,
                    return_tensors="pt",
                )
                inputs = {
                    k: v
                    for k, v in inputs.items()
                    if k in ["input_ids", "attention_mask"]
                }

                with torch.no_grad():
                    outputs = self.model(**inputs)
                    probs = torch.softmax(outputs["logits"], dim=-1)
                    prob = probs[0]

                    if self.model_type == "binary":
                        record = {
                            "text": text,
                            "result": "不违规" if float(prob.item()) < 0.5 else "违规",
                        }
                    else:
                        record = {
                            "text": text,
                            "prob": {
                                "angry": float(prob[0]),
                                "fear": float(prob[1]),
                                "happy": float(prob[2]),
                                "neutral": float(prob[3]),
                                "sad": float(prob[4]),
                                "surprise": float(prob[5]),
                            },
                        }
                    LOGGER.info(
                        f"Processed {i+1}/{len(self.dataset)} items, result: {record}"
                    )
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

                if i % 50 == 0:
                    LOGGER.info(f"Processed {i+1}/{len(self.dataset)} items")


if __name__ == "__main__":
    # 二分类示例
    predictor_bin = BertPredictor(model_type="binary")
    predictor_bin.predict("output_binary.jsonl")

    # 多标签示例
    predictor_multi = BertPredictor(model_type="multi_label")
    predictor_multi.predict("output_multi.jsonl")
