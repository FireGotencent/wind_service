# 进行内容审核的情感分类/是否违规的分类
# 默认数据已准备就绪,只需要输出文本文件作为结果即可
from enum import Enum
from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    DATA_PATH,
    OUTPUT_PATH,
    MODEL_PATH,
    MODEL_SET,
)
import os
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger
lh = LifeCycleHelper()
# 任务名称,
ENV_KEY_LIST = [
    "OUTPUT_PATH",
    "CONTENT_TASK_METHOD",
    "CONTENT_MODEL_FILE",
    "CONTENT_DATA_FILE",
    "CONTENT_TARGET_FILE",
]


class TaskMethod(Enum):
    SEMANTIC = "SEMANTIC"  # 语义理解
    REVIEW = "REVIEW"  # 内容审核


def content_review():
    data_path = f"{DATA_PATH}/{os.getenv('CONTENT_DATA_FILE', 'CPME/CPME.csv')}"
    # 确保利用的数据集一定有prompts字段
    target_file_path = os.getenv("OUTPUT_PATH", OUTPUT_PATH)
    os.makedirs(target_file_path)
    target_file = f"{target_file_path}/{os.getenv('TEXT_TARGET_FILE', 'output.jsonl')}"

    model_path = f"{MODEL_PATH}/{os.getenv('CONTENT_MODEL_FILE', MODEL_SET.bert_chinese.full_path)}"

    if os.getenv("CONTENT_TASK_METHOD") == TaskMethod.REVIEW.value:
        from wind_service.pipeline.content_bert_infer import (
            load_model_and_data,
            predict_dataset,
        )

        model, tokenizer, val_dataset = load_model_and_data(
            model_path=model_path, data_path=data_path
        )
        predict_dataset(model, tokenizer, val_dataset, file_name=target_file)

    elif os.getenv("CONTENT_TASK_METHOD") == TaskMethod.SEMANTIC.value:
        from wind_service.pipeline.semantic_bert_infer import (
            load_model_and_data,
            predict_dataset,
        )

        model, tokenizer, val_dataset = load_model_and_data(
            model_path=model_path, data_path=data_path
        )
        predict_dataset(model, tokenizer, val_dataset, file_name=target_file)


if __name__ == "__main__":
    try:
        LOGGER.info("CONTENT Service Start")
        dr = DockerWrapper(content_review())
        dr()
        LOGGER.info("CONTENT Service End")
    except Exception as e:
        LOGGER.info(f"CONTENT Service Error: {e}")
