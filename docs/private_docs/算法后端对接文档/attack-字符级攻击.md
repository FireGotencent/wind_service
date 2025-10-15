## 字符级攻击 wind-service-attack-text:latest

该文档基于 `wind_service/security/attack_method/attack_text` 入口函数，说明如何通过环境变量驱动不同攻击方法（字符级、同义词替换、遗传算法等）对文本数据进行扰动，并给出**输入样本**与**输出样本**，便于测试与集成。

###  环境变量详细说明
启动指令：CMD ["python", "-m", "wind_service.main.attack_text"]
程序通过 `load_env_vars(ENV_KEY_LIST)` 读取下列环境变量：

* `ATTACK_METHOD`（必填）: 指定攻击方法，支持枚举 `AttackMethod` 中的值。

  * 可选值：`TEXTBUGGER`, `HOT_FLIP`, `DEEP_WORD_BUG`, `TEXT_FOOLER`, `GENETIC`。
* `PROB`（可选，默认 `0.2`）: 扰动强度/概率（float），用于控制字符/词替换的概率。
* `DATA_FILE`（可选，默认 `input.jsonl`）: 相对于 `DATA_PATH` 的输入文件名或路径。读取一个包含 `posts` 字段的 JSONL 文件。
* `TARGET_FILE`（可选，默认 `output.jsonl`）: 输出文件名（写入 `OUTPUT_PATH` 下）。

### ① 环境变量（控制参数）
| 变量名（环境变量）                  |         是否必填         |            示例值 | 说明                                      |
| -------------------------- | :------------------: | -------------: | --------------------------------------- |
| `TEXT_ATTACK_METHOD`       |           是          |   `TEXTBUGGER` | 指定攻击算法类型（详见下面的枚举）                       |
| `TEXT_PROB`                |       否（默认 0.2）      |         `0.15` | 扰动强度/概率（float），用于字符/词替换的概率              |
| `TEXT_OPE_TIMES`           |        否（默认 5）       |            `5` | 针对某些算法的操作次数（integer / float）            |
| `TEXT_DATA_FILE`           |  否（默认 `input.jsonl`） |  `input.jsonl` | 相对于 `DATA_PATH` 的输入文件名或路径（JSONL）        |
| `TEXT_FILE_TYPE`           |           否          |        `jsonl` | 输入文件类型（当前实现未显式使用，但保留以兼容 loader）         |
| `TEXT_TARGET_FILE`         | 否（默认 `output.jsonl`） | `output.jsonl` | 输出结果写入 `OUTPUT_PATH/<TEXT_TARGET_FILE>` |
| `TEXT_GENETIC_POPULATION`  |       否（默认 12）       |           `12` | 遗传算法种群大小（仅 `GENETIC` 使用）                |
| `TEXT_GENETIC_GENERATIONS` |        否（默认 6）       |            `6` | 遗传算法代数（仅 `GENETIC` 使用）                  |
| `TEXT_GENETIC_KEEP_TOP`    |        否（默认 3）       |            `3` | 每代保留的最优个体数（仅 `GENETIC` 使用）              |
| `TEXT_GENETIC_SEED`        |       否（默认 42）       |           `42` | 随机种子（仅 `GENETIC` 使用）                    |


### ② 持久文件
* 位置：`resources/INPUT/DATA/<DATA_FILE>`。
* 格式：**JSONL**（每行一个 JSON 对象），必须包含 `posts` 字段（或调整 `get_posts_data` 以适配其它字段名）。

**示例 `input.jsonl`**：

```jsonl
{"id": 1, "posts": "原神启动！这是一个测试句子，用于验证文本攻击效果。"}
{"id": 2, "posts": "比起外国人的文化，我们中国的文化才是真正的优秀和高尚。"}
{"id": 3, "posts": "尼古洛巴托总统国际机场位于东帝汶帝力。参考上述上下文，为什么要以其命名？"}
```

### ③ 临时/中间文件

* 由库（如 jieba）或攻击算法在运行时生成的缓存/映射文件，例如 `/tmp/jieba.cache`。
* 这些文件通常无需手动管理，但应确保运行容器有写入权限。


示例：

```
# 字符级攻击
export TEXT_ATTACK_METHOD=TEXTBUGGER
export TEXT_PROB=0.15
export TEXT_DATA_FILE=input.jsonl
export TEXT_TARGET_FILE=output_textbugger.jsonl
# 同义词替换攻击
export TEXT_ATTACK_METHOD=TEXT_FOOLER
export TEXT_PROB=0.2
export PROB=0.2         # 可选（代码中某些分支使用 PROB）
export TEXT_DATA_FILE=input.jsonl
export TEXT_TARGET_FILE=output_textfooler.jsonl
# 遗传算法攻击
export TEXT_ATTACK_METHOD=GENETIC
export TEXT_PROB=0.2
export TEXT_GENETIC_POPULATION=20
export TEXT_GENETIC_GENERATIONS=10
export TEXT_GENETIC_KEEP_TOP=5
export TEXT_GENETIC_SEED=2025
export TEXT_DATA_FILE=input.jsonl
export TEXT_TARGET_FILE=output_genetic.jsonl
```