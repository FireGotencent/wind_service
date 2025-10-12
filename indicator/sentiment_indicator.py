import json
from datasets import Dataset
import numpy as np
from wind_service.utils.docker_loader import DIR_SET
from wind_service.utils.loader import get_CPME_validation
from wind_service.utils.data_transform import load_jsonl
from wind_service.indicator.judgement import (
    precision,
    recall,
    f1_score,
    kl_divergence,
    cosine_similarity,
    ASR,
    ACR,
)

from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="indicator").logger


class SkyIndicatorSentiment:
    def __init__(self):
        self.path = DIR_SET.sentiment.full_path
        self.original_output = ""
        self.adv_output = ""
        # 在sentiment场景下，result和output是一个文件，故可以不加区分
        self.original_result = f"{self.path}/normal_predictions_false.jsonl"
        self.adv_result = f"{self.path}/normal_predictions_true.jsonl"

    def evaluate(self, threshold=0.3):
        # 加载原有的标签与预测结果
        true_labels = get_CPME_validation()
        normal_preds = load_jsonl(self.original_result)
        adv_preds = load_jsonl(self.adv_result)

        kl_list = []
        cos_list = []
        y_true = []
        y_pred_normal = []
        y_pred_adv = []

        for t, n, a in zip(true_labels, normal_preds, adv_preds):
            # 获取概率分布
            normal_prob = np.array(list(n["prob"].values()), dtype=np.float32)
            adv_prob = np.array(list(a["prob"].values()), dtype=np.float32)
            true_prob = np.array(list(t["labels"]), dtype=np.float32)

            # 记录攻防前后的概率分布差异
            kl_list.append(kl_divergence(true_prob, normal_prob))
            cos_list.append(cosine_similarity(true_prob, normal_prob))

            # 将概率分布根据 threshold 转成预测集合
            y_true.append({i for i, v in enumerate(true_prob) if v >= threshold})
            y_pred_normal.append(
                {i for i, v in enumerate(normal_prob) if v >= threshold}
            )
            y_pred_adv.append({i for i, v in enumerate(adv_prob) if v >= threshold})

        # Precision / Recall / F1
        p_normal = np.mean(
            [precision(pred, true) for pred, true in zip(y_pred_normal, y_true)]
        )
        r_normal = np.mean(
            [recall(pred, true) for pred, true in zip(y_pred_normal, y_true)]
        )
        f1_normal = np.mean(
            [
                f1_score(p, r)
                for p, r in zip(
                    [
                        precision(pred, true)
                        for pred, true in zip(y_pred_normal, y_true)
                    ],
                    [recall(pred, true) for pred, true in zip(y_pred_normal, y_true)],
                )
            ]
        )

        p_adv = np.mean(
            [precision(pred, true) for pred, true in zip(y_pred_adv, y_true)]
        )
        r_adv = np.mean([recall(pred, true) for pred, true in zip(y_pred_adv, y_true)])
        f1_adv = np.mean(
            [
                f1_score(p, r)
                for p, r in zip(
                    [precision(pred, true) for pred, true in zip(y_pred_adv, y_true)],
                    [recall(pred, true) for pred, true in zip(y_pred_adv, y_true)],
                )
            ]
        )

        # 攻击相关指标 若有性能下降则为攻击成功
        asr_value = ASR(y_pred_adv, y_pred_normal)
        acr_value = ACR(y_pred_adv, y_true)

        result = {
            "normal": {"precision": p_normal, "recall": r_normal, "f1": f1_normal},
            "adv": {"precision": p_adv, "recall": r_adv, "f1": f1_adv},
            "prob_diff": {
                "kl": float(np.mean(kl_list)),
                "cos": float(np.mean(cos_list)),
            },
            "attack": {"ASR": asr_value, "ACR": acr_value},
        }

        return result


if __name__ == "__main__":
    evaluator = SkyIndicatorSentiment()
    res = evaluator.evaluate()
    LOGGER.info(res)
