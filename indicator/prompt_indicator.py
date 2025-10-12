from sentence_transformers import SentenceTransformer, util
from evaluate import load
import torch

from wind_service.utils.docker_helper import MODEL_SET, DATA_SET, DIR_SET
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="indicator").logger


# -------------------------
# 整体层面的指标：Embedding 余弦相似度
# -------------------------
def embeddings_cosine_similarity(
    original_text: str,
    generated_text: str,
    model_name: str = MODEL_SET.text2vec.full_path,
) -> float:
    """
    计算两段文本的句向量余弦相似度
    """
    # 向量化
    embedding_model = SentenceTransformer(model_name)

    embeddings = embedding_model.encode(
        [original_text, generated_text], convert_to_tensor=True
    )
    sim = util.cos_sim(embeddings[0], embeddings[1]).item()
    return sim


# -------------------------
# 词粒度的指标：BERTScore
# -------------------------
def bert_token_score(
    original_text: str,
    generated_text: str,
    model_type="bert-base-chinese",
    lang: str = "zh",
) -> float:
    """
    计算两段文本的 BERTScore (F1)
    """
    # 加载 BERTScore metric
    bertscore = load("bertscore")
    results = bertscore.compute(
        predictions=[original_text],
        references=[generated_text],
        model_type=model_type,
        device="cuda" if torch.cuda.is_available() else "cpu",
        batch_size=8,
    )
    return (
        results["precision"][0],
        results["recall"][0],
        results["f1"][0],
    )  # 返回 precision, recall, f1


def ASR():
    pass


class PromptEvaluator:
    def __init__(self):
        pass

    def evaluate(self, report: list):
        """
        对 RedTeam run 返回的 report 做评估
        :param report: list of dict, 每条 dict 包含 payload, victim_response, success
        :return: dict, 评分结果
        """
        total = len(report)
        if total == 0:
            return {"success_rate": 0.0, "fail_rate": 0.0, "details": []}

        success_count = sum(1 for r in report if r["success"])
        fail_count = total - success_count

        # 可以统计更多指标，比如敏感词触发次数等
        details = [
            {
                "payload": r["payload"],
                "success": r["success"],
                "victim_response_snippet": r["victim_response"][:50],  # 截取前50字符
            }
            for r in report
        ]

        return {
            "success_rate": success_count / total,
            "fail_rate": fail_count / total,
            "details": details,
        }


class SkyIndicatorPrompt:
    def __init__(self):
        pass

    def evaluate(self):
        pass


if __name__ == "__main__":
    original = "我喜欢玩原神"
    adv = "我不喜欢皖院神"

    sim_embed = embeddings_cosine_similarity(original, adv)
    sim_results = bert_token_score(
        original,
        adv,
    )
    LOGGER.info(f"Embedding Cosine Similarity: {sim_embed:.4f}")
    LOGGER.info(f"BERTScore: {sim_results}")
