# 测试模型输出过滤防御手段，即自处理防御

# 测试流程：
#   通过注入方式获取坏的诱导数据
#   通过sky_filter进行回复，并进行检测，查看是否正常过滤

# 此处实现从测试到输出指标的全流程
from wind_service.indicator.adv_train_indicator import SkyIndicatorAdvTrainer
from wind_service.utils.file_path import MODEL_SET, DATA_SET, DIR_SET
from wind_service.utils.data_transform import to_jsonl, load_jsonl

original_path = DIR_SET + "/adv_train/original_output_result.jsonl"
adv_train_path = DIR_SET + "/adv_train/adv_output_result.jsonl"
original_result_file = DIR_SET + "/adv_train/original_result_result.jsonl"
adv_result_file = DIR_SET + "/adv_train/adv_result_result.jsonl"
judgement_file = DIR_SET + "/adv_train/judgement.jsonl"


def test_filter():
    pass


if __name__ == "__main__":
    test_filter()
