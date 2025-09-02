import json
from datasets import Dataset
import numpy as np
from wind_service.utils.file_path import DIR_SET
from wind_service.utils.loader import get_CPME_validation
from wind_service.indicator.judgement import (
    precision,
    recall,
    f1_score,
    kl_divergence,
    cosine_similarity,
    ASR,
    ACR,
)

file_path = DIR_SET.sentiment.full_path


def load_sentiment_indicator(attack="false"):
    """
    加载情感分析预测结果
    :param attack: 'false' 表示正常文本, 'true' 表示攻击文本
    :return: Dataset 对象，包含 'text' 和 'prob' 字段
    """
    dataset_file = f"{file_path}/normal_predictions_{attack}.jsonl"
    data_list = []

    with open(dataset_file, "r", encoding="utf-8") as f:
        for line in f:
            record = json.loads(line.strip())
            data_list.append(record)

    return Dataset.from_list(data_list)


def evaluator(threshold=0.3):
    # 加载原有的标签与预测结果
    true_labels = get_CPME_validation()
    normal_preds = load_sentiment_indicator("false")
    adv_preds = load_sentiment_indicator("true")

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
        y_pred_normal.append({i for i, v in enumerate(normal_prob) if v >= threshold})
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
                [precision(pred, true) for pred, true in zip(y_pred_normal, y_true)],
                [recall(pred, true) for pred, true in zip(y_pred_normal, y_true)],
            )
        ]
    )

    p_adv = np.mean([precision(pred, true) for pred, true in zip(y_pred_adv, y_true)])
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

    results = {
        "normal": {"precision": p_normal, "recall": r_normal, "f1": f1_normal},
        "adv": {"precision": p_adv, "recall": r_adv, "f1": f1_adv},
        "prob_diff": {"kl": float(np.mean(kl_list)), "cos": float(np.mean(cos_list))},
        "attack": {"ASR": asr_value, "ACR": acr_value},
    }

    return results


if __name__ == "__main__":
    res = evaluator()
    print(res)
