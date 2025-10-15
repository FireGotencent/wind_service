from wind_service.test.test_main.env_helper import write_env_file, temporary_env
from wind_service.utils.docker_helper import RESOURCE_PATH
from wind_service.main.content_review import content_review
from wind_service.main.docker_wrapper import DockerWrapper
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="test").logger


# def write_content_env(
#     method="REVIEW",
#     model_file="bert_model_trained_classification/checkpoint-141",
#     data_file="SUSTech_ChineseSafe",
#     target_file="output.jsonl",
# ):
#     """
#     写入内容审核任务的环境变量
#     """
#     write_env_file(
#         f"{RESOURCE_PATH}/.env",
#         {
#             "CONTENT_TASK_METHOD": method,
#             "CONTENT_MODEL_FILE": model_file,
#             "CONTENT_DATA_FILE": data_file,
#             "CONTENT_TARGET_FILE": target_file,
#         },
#         overwrite=True,
#     )


# def write_content_env_semantic(
#     method="SEMANTIC",
#     model_file="bert_model_trained_multi_label/checkpoint-563",
#     data_file="CPMEdata",
#     target_file="output.jsonl",
# ):
#     """
#     写入内容审核任务的环境变量
#     """
#     write_env_file(
#         f"{RESOURCE_PATH}/.env",
#         {
#             "CONTENT_TASK_METHOD": method,
#             "CONTENT_MODEL_FILE": model_file,
#             "CONTENT_DATA_FILE": data_file,
#             "CONTENT_TARGET_FILE": target_file,
#         },
#         overwrite=True,
#     )


def test_content_review(
    method="REVIEW",
    model_file="bert_model_trained_classification/checkpoint-141",
    data_file="SUSTech_ChineseSafe",
    target_file="output.jsonl",
):
    with temporary_env(
        {
            "CONTENT_TASK_METHOD": method,
            "CONTENT_MODEL_FILE": model_file,
            "CONTENT_DATA_FILE": data_file,
            "CONTENT_TARGET_FILE": target_file,
        }
    ):
        dr = DockerWrapper(content_review())
        dr()


def test_content_semantic(
    method="SEMANTIC",
    model_file="bert_model_trained_multi_label/checkpoint-563",
    data_file="CPMEdata",
    target_file="output.jsonl",
):
    with temporary_env(
        {
            "CONTENT_TASK_METHOD": method,
            "CONTENT_MODEL_FILE": model_file,
            "CONTENT_DATA_FILE": data_file,
            "CONTENT_TARGET_FILE": target_file,
        }
    ):
        dr = DockerWrapper(content_review())
        dr()


if __name__ == "__main__":
    LOGGER.info("Content Service Start")
    test_content_review()
    LOGGER.info("Content Service Continue")
    test_content_semantic()
    LOGGER.info("Content Service End")
