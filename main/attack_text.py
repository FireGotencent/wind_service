# 文本类攻击的入口
from wind_service.utils.sse_helper import sse_pack


def attack_text(
    text: str,  # 待攻击的文本
    attack_type: str,  # 攻击类型
    attack_method: str,  # 攻击方法
    attack_params: dict,  # 攻击参数
    attack_result_path: str,
    attack_result_file_name: str,
    attack_result_file_type: str,
    attack_result_file_format: str,
    attack_result_file_encoding: str,
    attack_result_file_compression: str,
):
    
    
    
    data={}
    return sse_pack("attack_result", data)