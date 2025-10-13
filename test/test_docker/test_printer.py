from wind_service.wind_logs.logger import Logger
from wind_service.utils.sse_helper import SSEStdout

LOGGER = Logger(name="HELPER").logger
if __name__ == "__main__":
    data = {"message": "Hello, World!"}
    LOGGER.info(data)

    # 使用方法
    new_out = SSEStdout()
    new_out()

    print("这条输出会被包装为 SSE")

    for i in range(5):
        print(f"进度：{i+1}/5")

    data = {"message": "Hello, World!"}
    LOGGER.info(data)
