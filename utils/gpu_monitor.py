import torch

from wind_service.utils import sse_helper

sse_helper.setup_sse_environment()


def get_dynamic_max_memory(reserve_gb=1):
    """
    动态获取 max_memory 配置，避免 OOM
    :param reserve_gb: 每张卡预留多少显存(GB)不使用
    :return: dict, 可直接传给 from_pretrained 的 max_memory
    """
    max_memory = {}
    n_gpus = torch.cuda.device_count()

    for i in range(n_gpus):
        free_mem, total_mem = torch.cuda.mem_get_info(i)
        free_gb = free_mem / (1024**3)
        usable_gb = max(free_gb - reserve_gb, 0)  # 预留空间
        max_memory[i] = f"{usable_gb:.2f}GiB"

    return max_memory
