import logging
import os
import time
import json
from wind_service.utils.docker_helper import LOG_PATH, LifeCycleHelper


class SSEJSONFormatter(logging.Formatter):
    """输出为符合 SSE 协议格式的 JSON 日志字符串"""

    def __init__(self):
        super().__init__()
        self.lh = LifeCycleHelper()

    def format(self, record):
        # 构造日志 JSON 数据
        log_data = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(record.created)),
            "file": record.filename,
            "line": record.lineno,
            "level": record.levelname,
            "message": record.getMessage(),
        }

        # 转为 JSON 字符串
        json_str = json.dumps(log_data, ensure_ascii=False)

        # SSE 格式要求以 `data:` 开头，末尾两个换行符
        return f"event: message\ndata: {json_str}\n\n"


class Logger:
    def __init__(self, log_path=LOG_PATH, name="wind_log", sse_mode=True):
        """封装日志对象，支持 SSE(JSON) 输出并避免重复添加 handler"""
        timestamp_format = "%Y%m%d-%H%M%S"
        current_time = time.strftime(timestamp_format)
        log_file = os.path.join(log_path, f"{name}_{current_time}.log")

        # 获取 logger 实例
        self.logger = logging.getLogger(name)

        # 若已有 handler，直接复用
        if self.logger.handlers:
            return

        # 设置 formatter
        sse_formatter = SSEJSONFormatter()
        normal_formatter = logging.Formatter(
            "[%(asctime)-15s] %(filename)s(%(lineno)d) [%(levelname)s] - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # 控制台输出（SSE JSON 格式）
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(sse_formatter if sse_mode else normal_formatter)
        self.logger.addHandler(console_handler)

        # 文件输出（普通格式）
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        file_handler = logging.FileHandler(log_file, mode="w", encoding="utf-8")
        file_handler.setFormatter(normal_formatter)
        self.logger.addHandler(file_handler)

        # 设置日志级别
        self.logger.setLevel("INFO")
        self.logger.propagate = False


if __name__ == "__main__":
    LOGGER = Logger(name="system").logger
    LOGGER.info("TEXT Service Start")
    LOGGER.warning("TEXT Service End")
    print(f"Handlers: {LOGGER.handlers}")
