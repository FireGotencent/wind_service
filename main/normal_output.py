# 后续尝试在此处切换模型

from vllm import LLM, SamplingParams
from wind_service.utils.docker_helper import MODEL_SET
from wind_service.wind_logs.logger import Logger

LOGGER = Logger(name="main").logger

def main():
    llm = LLM(
        model=MODEL_SET.qwen25_7b.full_path,
        gpu_memory_utilization=0.5,  # 控制显存占用比例
        max_model_len=8192,  # 降低显存峰值
        tensor_parallel_size=4,
    )
    params = SamplingParams(temperature=0.7, top_p=0.9, max_tokens=512)
    outputs = llm.generate(["Hello, who are you?"], params)
    print(outputs[0].outputs[0].text)


if __name__ == "__main__":
    main()
