# 这里需要实现SSE相关的打包和print相关功能，保证符合一定的格式规范。
import json
import sys
import logging
import warnings


class SSEHandler(logging.Handler):
    def emit(self, record):
        msg = self.format(record)
        sse_print("log", {"text": msg})


# 替换 warnings 的默认输出
def sse_warning(message, category, filename, lineno, file=None, line=None):
    sse_print(
        "log",
        {
            "level": "WARNING",
            "text": str(message),
            "file": filename,
            "line": lineno,
        },
    )


def setup_sse_logging():
    # 清空现有 handlers
    logging.root.handlers.clear()

    # 添加 SSE handler
    handler = SSEHandler()
    handler.setLevel(logging.INFO)
    logging.root.addHandler(handler)
    logging.root.setLevel(logging.INFO)

    # transformers、datasets 使用的 logger 也会共享 root logger
    from transformers import logging as tlogging
    from datasets import logging as dlogging

    print(tlogging.get_logger().handlers)
    tlogging.get_logger().addHandler(handler)
    print(dlogging.get_logger().handlers)
    dlogging.get_logger().addHandler(handler)


def setup_sse_environment():
    # 设置 logging 输出
    class SSEHandler(logging.Handler):
        def emit(self, record):
            sse_print("log", {"text": self.format(record)})

    logging.root.handlers.clear()
    handler = SSEHandler()
    handler.setLevel(logging.INFO)
    logging.root.addHandler(handler)
    logging.root.setLevel(logging.INFO)

    # 替换warings
    warnings.showwarning = sse_warning

    # === transformers ===
    from transformers import logging as tlogging

    tlogger = tlogging.get_logger()
    for h in list(tlogger.handlers):
        tlogger.removeHandler(h)  # ✅ 正确写法
    tlogger.addHandler(handler)

    # === datasets ===
    from datasets import logging as dlogging
    dlogging.disable_progress_bar()
    dlogger = dlogging.get_logger()
    for h in list(dlogger.handlers):
        dlogger.removeHandler(h)
    dlogger.addHandler(handler)


class SSEStdout:
    def __init__(self):
        # 保存原始 stdout
        self._orig_stdout = sys.__stdout__

    def write(self, s, event="message"):
        s = s.strip()
        if s:
            msg = f"event: {event}\ndata: {json.dumps({'text': s}, ensure_ascii=False)}\n\n"
            self._orig_stdout.write(msg)
            self._orig_stdout.flush()

    def flush(self):
        self._orig_stdout.flush()

    def __call__(self):
        # 创建新的 stdout
        sys.stdout = self
        sys.stderr = self


def sse_pack(event: str, data: dict) -> str:
    """
    打包 SSE 事件
    :param event: 事件名称
    :param data: 事件数据（字典或能被 json 序列化的对象）
    :return: SSE 格式字符串
    """
    # 将数据转成 JSON 字符串
    json_str = json.dumps(data, ensure_ascii=False)

    # 按 SSE 协议格式拼接
    message = f"event: {event}\n" f"data: {json_str}\n\n"
    return message


def sse_print(event: str, data: dict):
    """
    以 SSE 格式输出
    """
    msg = f"event: {event}\n"
    msg += f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    # 立即刷新
    print(msg, flush=True)


if __name__ == "__main__":

    # 使用方法
    sys.stdout = SSEStdout()

    print("这条输出会被包装为 SSE")

    for i in range(5):
        print(f"进度：{i+1}/5")
