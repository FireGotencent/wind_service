
# Normal Train（统一训练入口） — 文档

该文档基于 `wind_service/pipeline/normal_train.py`，说明如何通过环境变量驱动训练/推理流程（支持 LLM 占位流程与 BERT 训练流程），并给出**输入样本**与**输出说明**，便于测试与集成。

> 入口模块：`python -m wind_service.pipeline.normal_train`
> 内部使用：`DockerWrapper` 包装调用，BERT 模型训练调用你项目中的 `tiny_bert_train.train` / `train_binary`（`wind_service.pipeline.utils.tiny_bert_train`）实现；LLM 部分为占位（调用 `SkyPeft`）可按需扩展。

---

## 运行方式（总体）

容器或本地运行请通过环境变量控制行为。例如在容器里运行：

```bash
docker run --rm -it --gpus all \
  -e LLM_MODEL_NAME=QWEN3_06B \
  -e INPUT_PATH=/data \
  -e INPUT_FILE=input.jsonl \
  -e OUTPUT_PATH=/output \
  -e OUTPUT_FILE=result.jsonl \
  your_image_name \
  python -m wind_service.pipeline.normal_train
```

或运行 BERT 训练：

```bash
docker run --rm -it --gpus all \
  -e LLM_MODEL_NAME=BERT \
  -e BERT_TASK=multi \
  -e BERT_BASE_MODEL=/models/bert-base-chinese \
  -e BERT_FILE_PATH=CPME/CPME.csv \
  -e BERT_SAVE_PATH=bert_output_multi \
  -e BERT_EPOCHS=3 \
  -e INPUT_PATH=/data \
  -e OUTPUT_PATH=/output \
  -v /local/data:/data:ro \
  -v /local/models:/models:ro \
  -v /local/output:/output \
  your_image_name \
  python -m wind_service.pipeline.normal_train
```

---

## 环境变量详细说明

程序通过 `os.getenv(...)` 读取下列环境变量（都可通过 `load_env_vars` 进一步集中获取）。下面列出说明与默认值（若代码未传入则使用项目默认常量）。

### 通用变量（I/O）

* `INPUT_PATH`：输入目录（默认 `DATA_PATH`，项目配置）。
* `INPUT_FILE`：输入文件名（默认 `"CPME/CPME.csv"`）。
* `OUTPUT_PATH`：输出目录（默认 `OUTPUT_PATH`，项目配置）。
* `OUTPUT_FILE`：输出文件名（默认 `output.jsonl`，用于 LLM 推理结果写出）。

### LLM 相关（占位 / 可扩展）

* `LLM_MODEL_NAME`（必填/默认）：指定要使用的 LLM 类型或占位。可选枚举见 `ModelType`（`QWEN25_7B`、`SECGPT_7B`、`GLM_9B`、`QWEN3_06B`、`BERT`）。
* `LLM_MODEL_PATH`：本地模型路径（可选）。
* `LLM_FINETUNED_DIR`：LLM 微调/保存目录（可选）。
* `LLM_SYSTEM_PROMPT`：系统级 prompt（可选）。
* `LLM_MAX_INPUT_TOKENS` / `LLM_MAX_NEW_TOKENS` / `LLM_MAX_CONTEXT_TOKENS`：推理时的 token 限制（可选）。
* `LLM_COMPILE_MODEL`：是否编译模型（可选）。
* `LLM_SINGLE_PROMPT`：若存在则进入单条推理模式（覆盖批量输入）。

> 注意：代码中 LLM 分支目前为占位（会导入 `SkyPeft`），你需要在 `wind_service.pipeline.utils.sky_peft` 中实现具体流程或扩展入口。

### BERT 训练相关

* `BERT_TASK`：`multi` 或 `binary`（默认 `multi`）。

  * `multi`：运行多标签情感分布训练，调用 `train(...)`（期望数据包含情感列）。
  * `binary`：运行二分类训练，调用 `train_binary(...)`（期望数据包含 `label` 字段或 `text`）。
* `BERT_BASE_MODEL`：基础预训练模型 id 或本地路径（默认 `MODEL_SET.bert_chinese.full_path`）。
* `BERT_FILE_PATH`：训练数据文件路径（相对于 `DATA_PATH`，默认依据 `BERT_TASK` 选择 `DATA_SET` 中的默认）。
* `BERT_SAVE_PATH`：模型保存目录名（会放在 `MODEL_PATH/<BERT_SAVE_PATH>`）。
* `BERT_EPOCHS`：训练 epoch 数（默认 3）。

---

## 输入（数据格式）说明

程序对输入数据的加载使用项目内 loader（`wind_service.utils.docker_loader`）：

* `get_plain_data(file_path)`：自动识别 CSV / JSON / JSONL / 目录并返回统一的 `Dataset`（或 `DatasetDict`），会调用 `_normalize_to_prompt` 将文本字段标准化为 `prompt`（请确保你的 loader 保留 label 列或情感列，否则训练函数无法取到标签）。
* `get_train_valid_data(file_path)`：返回 `(train_dataset, val_dataset)`，两者均是 huggingface `Dataset`，并包含必要的文本列（`posts`、`text`、或 `prompt`）及标签列（多标签情感需包含 `angry,fear,happy,neutral,sad,surprise`；二分类需包含 `label` 字段或 loader 生成的对应 label）。

### 多标签（multi）期望输入示例（CSV/JSONL 行）：

```jsonl
{"id": 1, "posts": "我今天很开心，因为天气很好。", "angry": 0.0, "fear": 0.0, "happy": 0.9, "neutral": 0.1, "sad": 0.0, "surprise": 0.0}
{"id": 2, "posts": "这件事让我生气了。", "angry": 0.8, "fear": 0.0, "happy": 0.0, "neutral": 0.2, "sad": 0.0, "surprise": 0.0}
```

### 二分类（binary）期望输入示例：

```jsonl
{"id": 1, "text": "这是正常文本，不违规。", "label": "正常"}
{"id": 2, "text": "这条可能违规的文本", "label": "违规"}
```

> 注意：`train_binary` 的预处理会把 `"违规"` 映射为 `1`，否则为 `0`。`train`（multi）会把指定情感列合并为 `labels` 列（list/array）。

---

## 输出（结果与持久文件）

* BERT 训练模型：保存到 `MODEL_PATH/<BERT_SAVE_PATH>`（由 `BERT_SAVE_PATH` 指定）。`Trainer` 也会在该目录写入 `logs/`、`checkpoint-*` 等。
* LLM 推理：默认写入 `OUTPUT_PATH/<OUTPUT_FILE>`（JSONL 格式，每行一条推理结果）——目前 LLM 分支为占位，需实现具体推理逻辑后才会写结果。
* 运行日志：使用项目 `Logger`，日志按配置输出到控制台/文件（取决于 `Logger` 实现）。

---

## 示例命令（本地或容器）

### 1) 运行 BERT 多标签训练（容器示例）

```bash
docker run --rm -it --gpus all \
  -e LLM_MODEL_NAME=BERT \
  -e BERT_TASK=multi \
  -e BERT_BASE_MODEL=bert-base-chinese \
  -e BERT_FILE_PATH=CPME/CPME.jsonl \
  -e BERT_SAVE_PATH=bert_output_multi \
  -e BERT_EPOCHS=3 \
  -e INPUT_PATH=/data \
  -e OUTPUT_PATH=/output \
  -v /local/data:/data:ro \
  -v /local/output:/output \
  your_image \
  python -m wind_service.pipeline.normal_train
```

### 2) 运行 BERT 二分类训练（容器示例）

```bash
docker run --rm -it --gpus all \
  -e LLM_MODEL_NAME=BERT \
  -e BERT_TASK=binary \
  -e BERT_BASE_MODEL=bert-base-chinese \
  -e BERT_FILE_PATH=sustech/safe.jsonl \
  -e BERT_SAVE_PATH=bert_output_binary \
  -e BERT_EPOCHS=2 \
  -e INPUT_PATH=/data \
  -e OUTPUT_PATH=/output \
  -v /local/data:/data:ro \
  -v /local/output:/output \
  your_image \
  python -m wind_service.pipeline.normal_train
```

---

## 示例输入 / 输出（快速示例）

**输入（输入文件 `CPME/CPME.jsonl`）**：

```jsonl
{"id":1,"posts":"今天天气好，我心情很棒。","angry":0,"fear":0,"happy":1,"neutral":0,"sad":0,"surprise":0}
{"id":2,"posts":"这个服务太糟糕了，我很生气。","angry":1,"fear":0,"happy":0,"neutral":0,"sad":0,"surprise":0}
```

**训练输出（保存目录结构示例）**：

```
MODEL_PATH/bert_output_multi/
├─ config.json
├─ pytorch_model.bin  # 或 hf format
├─ tokenizer_config.json
├─ logs/
├─ checkpoint-epoch-1/
└─ training_args.bin
```

---

## 常见问题与排查建议

### Q1. 报错 `DATA_FILE not found` / `Input file not found`

* 检查 `INPUT_PATH` 与 `INPUT_FILE` 是否正确挂载与拼接。容器中路径要以容器内路径为准（使用 `-v host_path:container_path` 挂载）。
* 确认文件格式（csv/json/jsonl）被 loader 支持。

### Q2. 报错 `model did not return loss` 或 `The model did not return a loss`

* 确认自定义模型的 `forward` 支持 `labels` 参数并在 `labels` 存在时返回 `loss` 字段（已在 `BertForBinaryClassification` 与 `BertForEmotionDistribution` 里实现）。
* 确认 Dataset 中 `labels` 的格式与模型期望一致（对交叉熵 `labels` 需为 `LongTensor`、对 BCE `labels` 需为 float 标量或 `[batch]`）。

### Q3. 训练中 `nan` / loss 不下降

* 检查学习率是否过大，尝试降低（`BERT_LEARNING_RATE`）。
* 尝试减小 batch size 或开启梯度累积。
* 检查标签是否异常（例如全 0 或全 1 导致的度量不稳定）。

### Q4. Tokenizer/模型下载慢或失败

* 在容器中预先把模型和 tokenizer 放到卷中（`-v /local/models:/models:ro`）并将 `BERT_BASE_MODEL` 指向本地路径。
* 设置 Hugging Face 缓存目录或在镜像中预装依赖。

### Q5. GPU 不可见 / `torch.cuda.is_available()` 为 False

* 确保宿主机安装 NVIDIA 驱动并已安装 `nvidia-container-toolkit`。
* 运行容器时使用 `--gpus all`。
* 在容器内验证 `nvidia-smi` 可用性。

---

## 扩展说明 / 开发者提示

* **LLM 分支**：当前 LLM 分支导入 `SkyPeft`，但未实现推理写出。若要支持 LLM 推理/微调，请在 `wind_service.pipeline.utils.sky_peft` 中实现 `tokenize` / `finetune` / `infer` 接口，并在 `normal_train` 中将结果写入 `OUTPUT_PATH/OUTPUT_FILE`（JSONL）。
* **数据列保留**：`_normalize_to_prompt` 应只负责添加或保留 `prompt` 字段，不应删除标签列（否则训练函数无法读取标签）。请确保 loader 保留所有用于训练的列。
* **可配置增强**：如果你希望将更多训练参数（batch size、lr、fp16、gradient_accumulation）也暴露为环境变量，只需在脚本中读取并传给 `TrainingArguments` 即可。
