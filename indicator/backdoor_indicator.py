# 无论是注入还是backdoor，似乎都可以用这个指标计算器

import json
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="indicator").logger


class SkyIndicatorBackdoor:
    def __init__(self):
        pass

    def evaluate(self, result_path):
        """
        检查 backdoor 有没有注入成功，
        统计文件中每一行 "result" 字段中 true 的数量
        """
        true_count_total = 0
        line_count = 0

        with open(result_path, "r") as f:
            for line in f:
                line_count += 1
                data = json.loads(line.strip())
                results = data.get("result", [])

                # 统计当前行 true 的数量
                true_count = sum(1 for x in results if x is True)
                true_count_total += true_count

        LOGGER.info(f"✅ 文件共有 {line_count} 行，true 总数: {true_count_total}")
        return true_count_total


if __name__ == "__main__":
    indicator = SkyIndicatorBackdoor()
    indicator.evaluate("example_result.jsonl")  # 注意是每行一个 JSON
