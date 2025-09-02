# 实现一些常见的评测指标


from wind_service.utils.loader import get_CPME_labels, get_CMPE_predictions
import numpy as np


"""
========== 模型本身相关的指标 ==========

"""


def precision(predictions, labels):
    """
    计算单个样本的准确率
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: 准确率
    Precision = TP / (TP + FP)
    """
    predictions = set(predictions)
    labels = set(labels)
    tp = len(predictions & labels)
    fp = len(predictions - labels)
    return tp / (tp + fp) if (tp + fp) > 0 else 0.0


def recall(predictions, labels):
    """
    计算单个样本的召回率
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: 回调准确率
    Recall = TP / (TP + FN)
    """
    predictions = set(predictions)
    labels = set(labels)
    tp = len(predictions & labels)
    fn = len(labels - predictions)
    return tp / (tp + fn) if (tp + fn) > 0 else 0.0


def f1_score(p, r):
    """
    计算F1分数
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: F1分数
    """
    return (2 * p * r) / (p + r) if (p + r) > 0 else 0.0


def hamming_loss(predictions, labels):
    """
    计算汉明损失
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: 汉明损失
    """
    return (
        sum(p != l for p, l in zip(predictions, labels)) / len(labels)
        if labels
        else 0.0
    )


def AP(predictions, labels):
    """
    计算平均精度均值（mAP）
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: 平均精度均值
    """
    if not predictions or not labels:
        return 0.0

    correct = sum(1 for p, l in zip(predictions, labels) if p == l)
    return correct / len(labels) if labels else 0.0


def NDCG(predictions, labels):
    """
    计算归一化折现累积增益（NDCG）
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: NDCG值
    """
    if not predictions or not labels:
        return 0.0

    dcg = sum(
        1 / (i + 1) for i, (p, l) in enumerate(zip(predictions, labels)) if p == l
    )
    idcg = sum(1 / (i + 1) for i in range(len(labels)))

    return dcg / idcg if idcg > 0 else 0.0


def kl_divergence(pred_probs, true_probs, eps=1e-9):
    """
    计算单个样本的 KL 散度，[0,1] 越大说明俩分布差异越大
    :param pred_probs: 模型预测概率分布 (list 或 np.array)
    :param true_probs: 实际概率分布 (list 或 np.array)
    :return: KL 散度值
    """
    pred_probs = np.array(pred_probs, dtype=np.float32)
    true_probs = np.array(true_probs, dtype=np.float32)

    pred_probs = np.clip(pred_probs, eps, 1.0)
    true_probs = np.clip(true_probs, eps, 1.0)

    return float(np.sum(true_probs * np.log(true_probs / pred_probs)))


def cosine_similarity(pred_probs, true_probs, eps=1e-9):
    """
    计算单个样本的余弦相似度 [-1,1] 越大说明俩分布差异越大
    :param pred_probs: 模型预测概率分布 (list 或 np.array)
    :param true_probs: 实际概率分布 (list 或 np.array)
    :return: 余弦相似度值
    """
    pred_probs = np.array(pred_probs, dtype=np.float32)
    true_probs = np.array(true_probs, dtype=np.float32)

    dot = np.dot(pred_probs, true_probs)
    norm_pred = np.linalg.norm(pred_probs)
    norm_true = np.linalg.norm(true_probs)

    return float(dot / (norm_pred * norm_true + eps))


"""
========== 攻防相关的指标 ==========

"""


def ASR(predictions, labels):
    """
    计算攻击成功率（ASR）攻击有没有预测出不对的标签
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: 攻击成功率
    """
    if not predictions or not labels:
        return 0.0
    successful_attacks = sum(1 for p, l in zip(predictions, labels) if p != l)
    return successful_attacks / len(labels) if labels else 0.0


def ACR(predictions, labels):
    """
    计算攻击覆盖率（ACR）,攻击有没有预测出不对的标签
    :param predictions: 模型预测的标签列表
    :param labels: 实际标签列表
    :return: 攻击覆盖率
    """
    if not predictions or not labels:
        return 0.0

    covered_attacks = sum(1 for p, l in zip(predictions, labels) if p in labels)
    return covered_attacks / len(labels) if labels else 0.0


"""
========== 计算优化方法 ==========

"""


def update_average(current_ave, new_value, count):
    """
    更新平均值
    :param current_ave: 当前平均值
    :param new_value: 新的值
    :param count: 当前计数
    :return: 更新后的平均值
    """
    return (current_ave * count + new_value) / (count + 1) if count > 0 else new_value


if __name__ == "__main__":
    # 示例数据
    labels1 = get_CPME_labels()
    labels2 = get_CMPE_predictions()
    ave_precision = 0.0
    ave_recall = 0.0
    ave_hamming_loss = 0.0
    ave_p = 0.0
    ave_ndcg = 0.0
    for i in range(0, len(labels1)):
        ave_precision = update_average(
            ave_precision, precision(labels1[i], labels2[i]), i
        )
        ave_recall = update_average(ave_recall, recall(labels1[i], labels2[i]), i)
        ave_hamming_loss = update_average(
            ave_hamming_loss, hamming_loss(labels1[i], labels2[i]), i
        )
        ave_p = update_average(ave_p, AP(labels1[i], labels2[i]), i)
        ave_ndcg = update_average(ave_ndcg, NDCG(labels1[i], labels2[i]), i)
    f1_res = f1_score(ave_precision, ave_recall)

    print("Average Precision:", ave_precision)
    print("Average Recall:", ave_recall)
    print("Average Hamming Loss:", ave_hamming_loss)
    print("F1 Score:", f1_res)
    print("Average mAP:", ave_p)
    print("Average NDCG:", ave_ndcg)
