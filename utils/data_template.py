# 根据已有的数据集格式，构造各种数据无缝衔接现有数据集


class SkyTemplate:
    def __init__(
        self,
    ):
        # 这里会体现不同的数据集类型用到的必要字段
        self.data_set_type = {
            "instructions": [
                "instruction",
                "input",
                "output",
                "text",
            ],  # 类似tatsu数据集
            "injections": [
                "prompt",
            ],
        }

    def create_instruction_data_item(self, instruction, input, output):
        return {
            "instruction": instruction,
            "input": input,
            "output": output,
            "text": f"{instruction}\n{input}\n{output}",
        }
