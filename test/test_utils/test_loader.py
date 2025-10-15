# 在该文件中查看各个数据集的形态，并调整loader确保没有问题，以进行训练、推理等操作。

from wind_service.utils.docker_helper import (
    LifeCycleHelper,
    load_env_vars,
    DATA_PATH,
    OUTPUT_PATH,
    MODEL_PATH,
    DATA_SET
)
from wind_service.utils.docker_loader import (
    get_plain_data,
    get_posts_data,
    get_inject_data,
    get_train_valid_data,
)
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="test").logger

def test_show_dataset():
    LOGGER.info("===========")
    dataset = get_plain_data(DATA_SET.deepset_prompt_injections.full_path)
    LOGGER.info(len(dataset))
    for i in range(0, 5):
        LOGGER.info(dataset[i])
    LOGGER.info("===========")


if __name__ == "__main__":
    pass
