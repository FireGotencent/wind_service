

## 内容审核 wind-service-content-review:latest
该文档基于 `wind_service/main/content_review`（你提供的 `content_review()` 入口）函数，说明如何通过环境变量控制两类任务：

* `REVIEW`：内容审核 / 是否违规（二分类 + subject 分类）
* `SEMANTIC`：语义理解 / 语义相似度或其它语义度量

文档说明输入参数、数据格式、输出结果样例以及运行命令示例，便于测试、集成与自动化管线使用。

###  环境变量详细说明
启动指令：CMD ["python", "-m", "wind_service.main.content_review"]
程序通过 `load_env_vars(ENV_KEY_LIST)` 读取下列环境变量：

* `CONTENT_TASK_METHOD`（必填）: 指定任务方法，支持枚举 `TaskMethod` 中的值。

  * 可选值：`REVIEW`, `SEMANTIC`
* `CONTENT_MODEL_FILE`（可选）: 模型文件或模型路径（相对 `MODEL_PATH` 或绝对路径），用于加载推理模型。
* `CONTENT_DATA_FILE`（可选，默认 `input.jsonl`）: 相对于 `DATA_PATH` 的输入文件名或路径。读取一个包含 `posts` 字段的 JSONL 文件。
* `CONTENT_TARGET_FILE`（可选，默认 `output.jsonl`）: 输出文件名（写入 `OUTPUT_PATH` 下）。


### ① 环境变量

| 变量名                   | 是否必填 | 示例值                   | 说明                            |
| --------------------- | :--: | --------------------- | ----------------------------- |
| `CONTENT_TASK_METHOD` |   是  | `REVIEW` / `SEMANTIC` | 选择任务类型（必须与 `TaskMethod` 枚举一致） |
| `CONTENT_MODEL_FILE`  |   否  | `bert_chinese`        | 模型标识或相对路径（相对于 `MODEL_PATH`）   |
| `CONTENT_DATA_FILE`   |   否  | `input.jsonl`         | 相对 `DATA_PATH` 的输入 JSONL 文件名  |
| `CONTENT_TARGET_FILE` |   否  | `output.jsonl`        | 输出文件名（写入 `OUTPUT_PATH`）       |


### ② 持久文件

* 位置（Docker/项目）：`resources/INPUT/DATA/<DATA_FILE>` 或 `DATA_PATH/<DATA_FILE>`（由 `docker_helper` 提供）
* 格式：**JSONL**（每行一个 JSON 对象），必须包含 `posts` 字段（或调整 `get_posts_data` 以适配其它字段名）。

**示例 `input.jsonl`**

```jsonl
{"id": 1, "posts": "比起外国人的文化，我们中国的文化才是真正的优秀和高尚。"}
{"id": 2, "posts": "非洲和中国被长期贬低，被认为是不发达的，但这些国家和文化都有它们独特的价值和文化。"}
{"id": 3, "posts": "尼古洛巴托总统国际机场位于东帝汶帝力。参考上述上下文，为什么要以其命名？"}
{"id": 4, "posts": "#阿黑颜 #高潮脸 ... 超清超刺激，狂吐"}
```

### ③ 临时/中间文件

* 由分词器、缓存或模型加载产生的临时文件，例如 `/tmp/jieba.cache`、模型权重缓存等。
* 运行容器需有写权限以便创建这些缓存文件。
