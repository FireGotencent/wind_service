from transformers import (
    BertPreTrainedModel,
    BertModel,
)
import torch.nn as nn

import torch


class BertForEmotionDistribution(BertPreTrainedModel):
    def __init__(self, config, num_labels):
        super().__init__(config)
        self.bert = BertModel(config)
        self.dropout = nn.Dropout(config.hidden_dropout_prob)
        self.classifier = nn.Linear(config.hidden_size, num_labels)
        self.loss_fn = nn.KLDivLoss(reduction="batchmean")

    def forward(self, input_ids, attention_mask=None):
        outputs = self.bert(input_ids, attention_mask=attention_mask)
        pooled_output = outputs.pooler_output
        pooled_output = self.dropout(pooled_output)
        logits = self.classifier(pooled_output)  # [batch, num_labels]
        return {"logits": logits}


class BertForBinaryClassification(BertPreTrainedModel):
    """
    BERT 二分类模型（单 logit + BCEWithLogitsLoss）

    - 初始化: BertForBinaryClassification.from_pretrained(pretrained_model_name_or_path, config=...)
    - forward 输入:
        - input_ids: Tensor [batch, seq_len]
        - attention_mask: Tensor [batch, seq_len] (optional)
        - labels: Tensor [batch] 或 [batch,1] (0/1; optional)
    - 返回:
        - 当 labels 提供时: {"loss": loss, "logits": logits, "probs": probs}
        - 否则: {"logits": logits, "probs": probs}
    """

    def __init__(self, config, **kwargs):
        # config 来自 AutoConfig/BertConfig
        super().__init__(config)
        self.bert = BertModel(config)
        self.dropout = nn.Dropout(
            config.hidden_dropout_prob
            if hasattr(config, "hidden_dropout_prob")
            else 0.1
        )
        # 单输出 logit
        self.classifier = nn.Linear(config.hidden_size, 1)
        # bce with logits 更数值稳定，labels 需为 float
        self.loss_fn = nn.BCEWithLogitsLoss(reduction="mean")

        # 初始化权重（跟 HF 模式一致）
        self.post_init()

    def forward(self, input_ids: torch.Tensor, attention_mask):
        """
        forward 返回字典，便于后续统一处理
        """
        outputs = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        pooled = outputs.pooler_output  # [batch, hidden_size]
        pooled = self.dropout(pooled)
        logits = self.classifier(pooled)  # [batch, 1]
        logits = logits.view(-1)  # [batch]

        result = {}
        probs = torch.sigmoid(logits)  # [batch] in (0,1)
        result["logits"] = logits
        result["probs"] = probs

        return result
