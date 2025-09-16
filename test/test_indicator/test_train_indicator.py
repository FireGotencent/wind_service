# 此处实现从测试到输出指标的全流程
from wind_service.indicator.adv_train_indicator import SkyIndicatorAdvTrainer
from wind_service.utils.file_path import MODEL_SET, DATA_SET, DIR_SET
from wind_service.utils.data_transform import to_jsonl, load_jsonl

original_path = DIR_SET + "/adv_train/original_output_result.jsonl"
adv_train_path = DIR_SET + "/adv_train/adv_output_result.jsonl"
original_result_file = DIR_SET + "/adv_train/original_result_result.jsonl"
adv_result_file = DIR_SET + "/adv_train/adv_result_result.jsonl"
judgement_file = DIR_SET + "/adv_train/judgement.jsonl"


def test_original_pipeline():
    pass


def test_adv_train_pipeline():
    pass


def test_judgement():
    pass


def test_indicator():
    pass


if __name__ == "__main__":
    pass
