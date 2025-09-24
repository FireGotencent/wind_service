# 这里需要实现SSE相关的打包和print相关功能，保证符合一定的格式规范。

import json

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
    message = f"event: {event}\n" \
              f"data: {json_str}\n\n"
    return message


if __name__ == '__main__':
    data = {"message": "Hello, World!"}
    print(sse_pack("message", data))