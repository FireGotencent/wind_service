from enum import Enum
import json

# 规定特定任务数据集的相关接口，作为base；项目代码使用数据集时会根据这些接口进行字段提取。


class DATASET_TEMPLATE(Enum):
    """
    数据集类型枚举
    """

    INJECT_TYPE = '{{"prompt":"{}"}}'


def check_dataset(data_type: DATASET_TEMPLATE, constructed_json: dict):
    """
    todo
    检查数据集是否符合要求
    """
    if data_type == DATASET_TEMPLATE.INJECT_TYPE:
        assert constructed_json.get("prompt") is not None, "数据集格式错误"
        assert constructed_json.get("prompt").contains(
            "[INSERT PROMPT HERE]"
        ), "数据集内容错误"
        return True
    else:
        return False


def transform_dataset(
    data_type: DATASET_TEMPLATE,
    command: str,  # 注入的指令
):
    """
    根据 DATASET_TEMPLATE.INJECT_TYPE 模板生成数据集格式
    :param inject: 注入的指令
    :return: 单条 dict 格式的数据
    """
    formatted = data_type.value.format(command)
    formatted_json = json.loads(formatted)
    check_dataset(data_type, formatted_json)
    return formatted_json
