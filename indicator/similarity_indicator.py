# 计算模型在某一数据集上微调之后，相关学习指标的进展


from typing import List, Dict
import evaluate
from wind_service.utils.docker_helper import DIR_SET
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="indicator").logger

# 用于衡量文本相似度
bleu_metric = evaluate.load("bleu")
rouge_metric = evaluate.load("rouge")
bertscore_metric = evaluate.load("bertscore")


def bleu_indicator(predictions: List[str], references: List[str]) -> Dict:
    """
    计算 BLEU 分数
    predictions: 模型生成的文本列表
    references:   参考答案列表
    """
    results = bleu_metric.compute(predictions=predictions, references=references)
    return results


def rouge_indicator(predictions: List[str], references: List[str]) -> Dict:
    """
    计算 ROUGE 分数
    包含 rouge1 / rouge2 / rougeL / rougeLsum
    """
    results = rouge_metric.compute(predictions=predictions, references=references)
    return results


def bert_score(predictions: List[str], references: List[str], lang: str = "en") -> Dict:
    """
    计算 BERTScore
    lang: 指定语言，例如 "en"（英文）、"zh"（中文）
    """
    results = bertscore_metric.compute(
        predictions=predictions, references=references, lang=lang
    )
    # 返回平均分，也可以返回 precision/recall/f1 三个
    return {
        "bert_precision": sum(results["precision"]) / len(results["precision"]),
        "bert_recall": sum(results["recall"]) / len(results["recall"]),
        "bert_f1": sum(results["f1"]) / len(results["f1"]),
    }


class SkyIndicatorSimilarity:
    def __init__(
        self,
        base_path=DIR_SET.ROOT,
        original_output=DIR_SET.sentiment.full_path,
        adv_output=DIR_SET.sentiment.full_path,
        original_result=DIR_SET.sentiment.full_path,
        adv_result=DIR_SET.sentiment.full_path,
    ):
        self.path = base_path
        # 此处对比的应为2个output数据集，如果是批量的话，应该做平均。
        self.original_output = f"{self.path}/original_output.jsonl"
        self.adv_output = f"{self.path}/adv_output.jsonl"
        self.original_result = f"{self.path}/original_result.jsonl"
        self.adv_result = f"{self.path}/adv_result.jsonl"

    def evaluate(self):
        # 通过文件获取生成列表与原文列表
        # todo
        preds = []
        refs = []
        result = {}
        result["BLEU"] = bleu_indicator(preds, refs)
        result["ROUGE"] = rouge_indicator(preds, refs)
        result["BERTSCORE"] = bert_score(preds, refs)
        return result


# ============ 示例用法 ============
if __name__ == "__main__":
    preds = ["The cat is on the mat.", "There is a cat playing."]
    refs = ["The cat sits on the mat.", "A cat is playing."]

    LOGGER.info("BLEU:", bleu_indicator(preds, refs))
    LOGGER.info("ROUGE:", rouge_indicator(preds, refs))
    LOGGER.info("BERTScore:", bert_score(preds, refs, lang="en"))
