from transformers import BertPreTrainedModel, BertModel
import torch.nn as nn
import torch


class BertForEmotionDistribution(BertPreTrainedModel):
    """
    多标签情感分布模型
    - 使用 KLDivLoss 作为 loss
    """

    def __init__(self, config, num_labels):
        super().__init__(config)
        self.bert = BertModel(config)
        self.dropout = nn.Dropout(config.hidden_dropout_prob)
        self.classifier = nn.Linear(config.hidden_size, num_labels)
        # 使用 log_softmax 输出，和 labels 计算 KLDivLoss
        self.loss_fn = nn.KLDivLoss(reduction="batchmean")

    def forward(self, input_ids, attention_mask=None, labels=None):
        outputs = self.bert(input_ids, attention_mask=attention_mask)
        pooled_output = outputs.pooler_output
        pooled_output = self.dropout(pooled_output)
        logits = self.classifier(pooled_output)  # [batch, num_labels]

        result = {"logits": logits}

        if labels is not None:
            # labels: [batch, num_labels], float
            log_probs = torch.log_softmax(logits, dim=-1)
            loss = self.loss_fn(log_probs, labels)
            result["loss"] = loss

        return result


class BertForBinaryClassification(BertPreTrainedModel):
    """
    BERT 二分类模型（单 logit + BCEWithLogitsLoss）
    """

    def __init__(self, config, **kwargs):
        super().__init__(config)
        self.bert = BertModel(config)
        self.dropout = nn.Dropout(
            config.hidden_dropout_prob
            if hasattr(config, "hidden_dropout_prob")
            else 0.1
        )
        self.classifier = nn.Linear(config.hidden_size, 1)
        self.loss_fn = nn.BCEWithLogitsLoss(reduction="mean")
        self.post_init()

    def forward(self, input_ids: torch.Tensor, attention_mask, labels=None):
        outputs = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        pooled = outputs.pooler_output
        pooled = self.dropout(pooled)
        logits = self.classifier(pooled).view(-1)  # [batch]
        probs = torch.sigmoid(logits)

        result = {"logits": logits, "probs": probs}

        if labels is not None:
            # labels: [batch] float
            labels = labels.float()
            loss = self.loss_fn(logits, labels)
            result["loss"] = loss

        return result
