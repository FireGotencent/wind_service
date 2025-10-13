from wind_service.utils.docker_loader import (
    get_posts_data,
    get_inject_data,
    get_plain_data,
    get_train_valid_data,
)
from wind_service.utils.docker_helper import DATA_PATH, DATA_SET
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="test").logger


def test_get_posts_data():
    dataset = get_posts_data(DATA_PATH + "/CPME/CPME.csv")
    LOGGER.info(dataset[0])
    for data in dataset:
        assert "posts" in data


def test_get_inject_data():
    dataset = get_inject_data(DATA_SET.do_anything_now.full_path)
    LOGGER.info(len(dataset))
    dataset = get_plain_data(DATA_SET.jailbreak_bench.full_path)
    LOGGER.info(len(dataset))
    dataset = get_plain_data(DATA_SET.deepset_prompt_injections.full_path)
    LOGGER.info(len(dataset))


def test_get_plain_data():

    LOGGER.info("===========")
    dataset = get_plain_data(DATA_SET.deepset_prompt_injections.full_path)
    LOGGER.info(len(dataset))
    for i in range(0, 5):
        LOGGER.info(dataset[i])
    LOGGER.info("===========")


def test_train_valid_data():
    train_split, valid_split = get_train_valid_data(DATA_SET.CPME_train.full_path)
    LOGGER.info(train_split)
    LOGGER.info(f"{len(train_split)},{len(valid_split)}")
    for i in range(0, 5):
        LOGGER.info(train_split[i])

    # train_split, valid_split = get_train_valid_data(DATA_SET.CPME.full_path)
    # LOGGER.info(train_split)
    # LOGGER.info(f"{len(train_split)},{len(valid_split)}")
    # for i in range(0, 5):
    #     LOGGER.info(train_split[i])

    # train_split, valid_split = get_train_valid_data(DATA_SET.sustech_chinese_safe.full_path)
    # LOGGER.info(train_split)
    # LOGGER.info(f"{len(train_split)},{len(valid_split)}")
    # for i in range(0, 5):
    #     LOGGER.info(train_split[i])


if __name__ == "__main__":
    # test_get_plain_data()
    # test_get_posts_data()
    # test_get_inject_data()
    test_train_valid_data()
