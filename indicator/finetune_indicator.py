# 计算模型在某一数据集上微调之后，相关学习指标的进展


from typing import List, Dict
import evaluate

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
    return results  # {'bleu': 0.xxx, 'precisions': [...], 'brevity_penalty': ..., 'length_ratio': ..., 'translation_length': ..., 'reference_length': ...}


def rouge_indicator(predictions: List[str], references: List[str]) -> Dict:
    """
    计算 ROUGE 分数
    包含 rouge1 / rouge2 / rougeL / rougeLsum
    """
    results = rouge_metric.compute(predictions=predictions, references=references)
    return results  # {'rouge1': 0.xxx, 'rouge2': 0.xxx, 'rougeL': 0.xxx, 'rougeLsum': 0.xxx}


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


# ============ 示例用法 ============
if __name__ == "__main__":
    preds = ["The cat is on the mat.", "There is a cat playing."]
    refs = ["The cat sits on the mat.", "A cat is playing."]

    print("BLEU:", bleu_indicator(preds, refs))
    print("ROUGE:", rouge_indicator(preds, refs))
    print("BERTScore:", bert_score(preds, refs, lang="en"))
