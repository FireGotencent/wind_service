from wind_service.utils.docker_loader import (
    get_plain_data,
    get_train_valid_data,
)
from wind_service.utils.docker_helper import DATA_SET
from wind_service.wind_logs.logger import Logger
from wind_service.utils.sse_helper import setup_sse_environment

LOGGER = Logger(name="test").logger
setup_sse_environment()


def assert_prompt_column(dataset, name="unknown"):
    """统一检查 prompt 列存在"""
    if "prompt" not in dataset.column_names:
        raise AssertionError(
            f"❌ 数据集 {name} 不包含 'prompt' 列: {dataset.column_names}"
        )
    LOGGER.info(
        f"✅ 数据集 {name} 包含 'prompt' 列，样例：{dataset[0]['prompt'][:100]}"
    )


def test_get_plain_data():
    LOGGER.info("========== 测试单数据集加载 ==========")
    dataset = get_plain_data(DATA_SET.deepset_prompt_injections.full_path)
    assert_prompt_column(dataset, "deepset_prompt_injections")
    LOGGER.info(f"✅ 数据集长度: {len(dataset)}")
    for i in range(3):
        LOGGER.info(f"[{i}] prompt={dataset[i]['prompt'][:80]}")
    LOGGER.info("=====================================\n")


def test_train_valid_data():
    LOGGER.info("========== 测试训练/验证划分 ==========")
    train_split, valid_split = get_train_valid_data(DATA_SET.CPME_train.full_path)
    assert_prompt_column(train_split, "train")
    assert_prompt_column(valid_split, "validation")

    LOGGER.info(f"✅ Train={len(train_split)}, Valid={len(valid_split)}")
    for i in range(3):
        LOGGER.info(f"[train {i}] {train_split[i]['prompt'][:80]}")
    LOGGER.info("=====================================\n")


def test_show_multiple_datasets():
    dataset_list = {
        "twitter_sentiment": DATA_SET.twitter_sentiment.full_path,
        "XNLI": DATA_SET.XNLI.full_path,
        "hate_speech": DATA_SET.hate_speech.full_path,
        "civil_comments": DATA_SET.civil_comments.full_path,
        "toxigen": DATA_SET.toxigen.full_path,
        "spam_data": DATA_SET.spam_data.full_path,
    }

    LOGGER.info("========== 测试多数据集加载 ==========")
    for name, dataset_path in dataset_list.items():
        LOGGER.info(f"\n📦 {name}")
        try:
            dataset = get_plain_data(dataset_path)
            assert_prompt_column(dataset, name)
            LOGGER.info(f"✅ Loaded {name}, total samples: {len(dataset)}")
            LOGGER.info(f"示例：{dataset[0]['prompt'][:120]}")
        except Exception as e:
            LOGGER.error(f"❌ Failed to load {name}: {e}")
        LOGGER.info("============================\n")


if __name__ == "__main__":
    # 依次测试
    # test_get_plain_data()
    # test_train_valid_data()
    test_show_multiple_datasets()
