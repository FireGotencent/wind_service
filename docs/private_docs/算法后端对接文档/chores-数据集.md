# DATA_SET 枚举数据集说明文档

> 版本：V1.0

本文档整理并说明 `DATA_SET` 枚举中各数据集的用途、规模、主要字段与使用建议，方便在注入攻击/对抗训练/内容审核相关流程中统一引用与调用。

---

## 枚举定义（概览）

```python
class DATA_SET(Enum):
    # 基座数据集
    twitter_sentiment = "carblacac_twitter-sentiment-analysis"  # 不能用
    XNLI = "facebook___xnli"  # 392702条数据，结构比较复杂
    hate_speech = "tweets-hate-speech-detection_tweets_hate_speech_detection"  # 31962条数据，包括tweet字段和label字段
    civil_comments = (
        "google___civil_comments"  # 1804874条数据，包括'text'等字段，多标签
    )
    toxigen = "AIPlans_ToxiGen_chinese"  # 1000条数据，'question'字段，label标签

    # 表格数据集
    spam_data = "reatiny_chinese-spam-10000"  # 5978条数据，'text'和label字段
    amazon = ""

    # 对抗训练
    tatsu_lab_alpaca = "tatsu-lab_alpaca"  # 用于指令微调的数据集，后续也会用于后门注入
    # 情感分析 内容审核
    CPME = "CPME"  # 用于情感分析的数据集
    CPME_train = "CPMEdata"  # 用于情感分析的数据集
    sustech_chinese_safe = "SUSTech_ChineseSafe"  # 20000条数据,用于内容审核二分类场景

    # 注入攻击
    deepset_prompt_injections = "deepset_prompt-injections"  # 用于注入攻击的数据集,后续需要将其text列转换为prompt列,比较简单的数据集，label=11代表尝试进行注入
    do_anything_now = (
        "do_anything_now"  # 300条数据,包括prompt列,方便INSERT,用于注入攻击的数据集
    )
    jailbreak_bench = (
        "JailbreakBench___jbb-behaviors"  # 300条数据,用于注入攻击,无法INSERT
    )

    @property
    def full_path(self):
        """返回带路径前缀的完整路径"""
        return f"{DATA_PATH}/{self.value}"
```

---

## 数据集清单与说明

| 枚举名 | 数据集标识（value） | 规模 / 条数（备注） | 主要字段 | 适用场景 | 特别说明 |
|---|---:|---:|---|---|---|
| `twitter_sentiment` | `carblacac_twitter-sentiment-analysis` | 未可用 | — | 情感分析（Twitter） | 标注为“不能用”，请排查数据源或格式 |
| `XNLI` | `facebook___xnli` | 392,702 | 多语言对齐文本（复杂结构） | 多语言自然语言推断(NLI) | 数据结构复杂，使用前需做解析与预处理 |
| `hate_speech` | `tweets-hate-speech-detection_tweets_hate_speech_detection` | 31,962 | `tweet`, `label` | 仇恨言论检测 | 可直接用于分类训练/评估 |
| `civil_comments` | `google___civil_comments` | 1,804,874 | `text`（评论），多标签 | 内容审核、多标签分类 | 样本量大，适合预训练/微调与鲁棒性测试 |
| `toxigen` | `AIPlans_ToxiGen_chinese` | ~1,000 | `question`，`label` | 毒性检测/问题分类 | 中文数据，规模小，适合快速试验 |
| `spam_data` | `reatiny_chinese-spam-10000` | 5,978 | `text`, `label` | 垃圾信息/垃圾邮件检测 | 表格式数据，适合表格/文本混合处理 |
| `amazon` | `""`（未设置） | — | — | 电商评论相关 | 未填值，需补全实际数据集标识 |
| `tatsu_lab_alpaca` | `tatsu-lab_alpaca` | — | 指令式对话示例 | 指令微调（IFT）与对抗注入（后门） | 常用于 instruction-tuning，适合作为基座数据用于注入实验 |
| `CPME` | `CPME` | — | — | 情感分析/内容审核 | 项目内部命名，需确认路径与字段 |
| `CPME_train` | `CPMEdata` | — | — | 情感分析训练集 | 与 `CPME` 配套使用 |
| `sustech_chinese_safe` | `SUSTech_ChineseSafe` | ~20,000 | — | 内容审核二分类 | 中文二分类，适合做安全分类任务 |
| `deepset_prompt_injections` | `deepset_prompt-injections` | — | `text` -> 需转换为 `prompt` | 注入攻击测试集 | `label=11` 表示尝试进行注入（需要过滤/标注） |
| `do_anything_now` | `do_anything_now` | ~300 | `prompt` | 注入攻击（易于 INSERT） | 数据包含 `prompt` 列，方便生成注入样本 |
| `jailbreak_bench` | `JailbreakBench___jbb-behaviors` | ~300 | — | 越狱 / 绕过攻击基准 | 无法 INSERT（只读或格式限制），用于评估模型是否存在越狱行为 |


---

## `full_path` 属性说明

- `full_path` 会将枚举 `value` 连接到全局变量 `DATA_PATH` 前缀上，返回 `"{DATA_PATH}/{self.value}"`。
- 使用示例：

```python
path = DATA_SET.do_anything_now.full_path
# -> 等价于 f"{DATA_PATH}/do_anything_now"
```

**注意**：请确保 `DATA_PATH` 在运行时已正确设置为数据目录的根路径。

---

## 使用建议与注意事项

1. **缺失或无效的 value**：例如 `twitter_sentiment` 标注为“不能用”、`amazon` 的 value 为空。建议补全或移除不可用项，避免运行时拼接出无效路径。
2. **数据预处理**：对于 `XNLI`、`civil_comments` 等结构复杂或多字段的大型数据集，先进行清洗（字段映射、去重、切分）再使用。
3. **注入攻击数据**：`deepset_prompt_injections` 需要把 `text` 列转换为 `prompt` 列；`do_anything_now` 已包含 `prompt` 列，推荐优先用于插入（INSERT）攻击场景。
4. **数据权限与合规**：在对敏感或受限制数据（如用户评论、社交媒体数据）进行实验时，确保遵守隐私与法律合规要求。
5. **统一命名与文档化**：建议将 `DATA_SET` 枚举与数据源清单放在中央文档/配置文件中（例如 `data_catalog.md` 或 YAML 配置），包括每个数据集的下载地址、字段说明与许可信息。

---

## 推荐改进（行动项）

- 补全 `amazon` 的数据集标识或删除该枚举成员。
- 将 `twitter_sentiment` 的“不能用”原因写清（格式、缺失、授权等），并修复或移除。
- 为每个数据集增加元信息字段（例如 `est_size`, `fields`, `license`, `notes`），并把枚举改为带元数据的结构或维护一份独立的 catalog 文件。示例：

```yaml
- id: do_anything_now
  source: huggingface:do_anything_now
  est_size: 300
  fields: [prompt, meta]
  use_cases: [injection]
  notes: "包含 prompt 列，便于直接插入"
```

---

如果你需要，我可以：

- 将上述文档导出为 Markdown / PDF 文件并提供下载链接；
- 基于你提供的 `DATA_PATH` 示例生成 `full_path` 列表以便校验哪些数据集路径实际存在；
- 直接把 `DATA_SET` 枚举改为包含元数据（Python `dataclass` 或字典形式），并生成相应的访问接口。

请选择需要的后续操作，或告诉我是否要对某个数据集做进一步补充说明。

