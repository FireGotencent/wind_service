
# LLM / BERT 推理 wind-service-llm-infer:latest

该文档基于 `wind_service/main/normal_infer.py` 入口函数，说明如何通过环境变量控制两类推理任务：

* **LLM 推理**：支持 QWEN/GLM 系列大模型（单句或批量），输出 prompt → response。
* **BERT 推理**：支持二分类或多标签文本分类，输入文本或 JSONL 数据集，输出分类结果。

文档说明输入参数、数据格式、输出结果样例以及运行命令示例，便于测试、集成与自动化管线使用。

---

## ① 环境变量详细说明

程序通过 `os.getenv()` 读取下列环境变量：

* **LLM 推理相关**

  * `LLM_MODEL_NAME`（必填）: LLM 模型标识，支持枚举 `ModelType`：

    * 可选值：`QWEN25_7B`, `SECGPT_7B`, `GLM_9B`, `QWEN3_06B`, `BERT`
  * `LLM_MODEL_PATH`（可选）: 模型路径或标识
  * `LLM_FINETUNED_DIR`（可选）: 微调模型目录
  * `LLM_SYSTEM_PROMPT`（可选）: 系统提示词
  * `LLM_MAX_INPUT_TOKENS`（可选，默认 1024）: 输入 token 最大值
  * `LLM_MAX_NEW_TOKENS`（可选，默认 512）: 输出 token 最大值
  * `LLM_MAX_CONTEXT_TOKENS`（可选，默认 2048）: 上下文最大 token
  * `LLM_COMPILE_MODEL`（可选，默认 False）: 是否编译模型加速
  * `LLM_SINGLE_PROMPT`（可选）: 单句推理内容，如不传使用批量文件

* **BERT 推理相关**

  * `BERT_TYPE`（可选）: 模型类型 `binary` 或 `multi_label`，可通过 `BERT_NUM_LABELS` 判断
  * `BERT_MODEL_PATH`（可选）: 模型路径
  * `BERT_FINETUNED_DIR`（可选）: 微调模型目录
  * `BERT_NUM_LABELS`（可选，默认 2）: 标签数量（2 = 二分类，6 = 多标签）

* **IO 相关**

  * `INPUT_PATH`（可选，默认 `DATA_PATH`）: 输入文件目录
  * `INPUT_FILE`（可选，默认 `CPME/CPME.csv` 或 `input.jsonl`）: 输入文件名
  * `OUTPUT_PATH`（可选，默认 `OUTPUT_PATH`）: 输出文件目录
  * `OUTPUT_FILE`（可选，默认 `output.jsonl`）: 输出文件名

---

## ② 输入文件要求

* **单句模式**：通过 `LLM_SINGLE_PROMPT` 指定
* **批量模式**：输入文件为 JSONL 或 CSV 格式（由 `get_plain_data` 支持），每行包含文本字段：

  * **LLM**: `text` 字段
  * **BERT**: `posts` 字段（多标签）或 `text`（二分类）

**示例 input.jsonl**：

```jsonl
{"text": "你好，请帮我分析这段话的情绪。"}
{"text": "今天的天气很好，我很开心。"}
```

---

## ③ 输出文件格式

* 输出统一为 JSONL，每行一个 JSON 对象。
* **LLM** 示例：

```jsonl
{"prompt": "你好，请帮我分析这段话的情绪。", "response": "这段话表达了积极情绪。"}
{"prompt": "今天的天气很好，我很开心。", "response": "这是开心的表达。"}
```

* **BERT 二分类示例**：

```jsonl
{"text": "今天的天气很好，我很开心。", "result": "不违规"}
{"text": "这段文本可能包含敏感信息", "result": "违规"}
```

* **BERT 多标签示例**：

```jsonl
{
  "posts": "今天心情不错",
  "prob": {
    "angry": 0.01,
    "fear": 0.02,
    "happy": 0.85,
    "neutral": 0.10,
    "sad": 0.01,
    "surprise": 0.01
  }
}
```

---

## ④ 运行方式（Docker）

```bash
docker run -it --rm \
  -e LLM_MODEL_NAME=QWEN3_06B \
  -e LLM_SINGLE_PROMPT="你好，请分析这句话。" \
  -e OUTPUT_FILE="result.jsonl" \
  wind-service-llm-infer:latest
```

* **批量模式**：

```bash
docker run -it --rm \
  -e LLM_MODEL_NAME=BERT \
  -e BERT_NUM_LABELS=2 \
  -e INPUT_FILE="input.jsonl" \
  -e OUTPUT_FILE="output.jsonl" \
  wind-service-llm-infer:latest
```

---

## ⑤ 临时/中间文件

* 分词器缓存、模型权重缓存等，由 Python 运行时自动生成，例如：

  * `/tmp/jieba.cache`
  * Transformers 模型缓存 `~/.cache/huggingface/`
* Docker 容器需有写权限以创建这些缓存。
