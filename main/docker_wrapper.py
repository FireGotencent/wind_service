# 服务容器的主流程,包括一个默认的功能循环,根据字段进行不同任务的划分.
# 流程：1.获取并解压zip到本项目文件夹内/data/data.zip,检查文件夹是否正确
#      2.根据环境变量字段执行不同的"任务"
#      3.压缩结果,输出结果到本文件夹下的/output/result.zip


from wind_service.utils.docker_helper import (
    ROOT_PATH,
    RESOURCE_PATH,
    LifeCycleHelper,
    DATA_PATH,
    OUTPUT_PATH,
    DATA_SET,
    ReportPath,
)
from wind_service.wind_logs.logger import Logger
import os

LOGGER = Logger(name="main").logger


class DockerWrapper:
    def __init__(self, func):
        self.func = func

    def __call__(self):
        try:
            # 0.解压获取数据
            lh = LifeCycleHelper()
            # unzip_res = lh.get_resource()
            # LOGGER.info(unzip_res)
            check_res = lh.check_resource()
            LOGGER.info(check_res)

            # 1.执行相关攻击算法
            event_type, res = self.func()
            LOGGER.info(res)

            # x.压缩输出数据
            # zip_res = lh.save_resource()
            # LOGGER.info(zip_res)

            return lh.get_sse(info=res, event=event_type)
        except Exception as e:
            return lh.get_sse(info=str(e), event="error")


def prepare_dataset():
    """统一准备数据集，支持单句或批量"""
    input_path = os.getenv("INPUT_PATH", DATA_PATH)
    input_file = os.getenv("INPUT_FILE", "CPME/CPME.csv")
    os.makedirs(input_path, exist_ok=True)

    dataset = []
    file_path = os.path.join(input_path, input_file)
    if not os.path.exists(file_path):
        LOGGER.error(f"Batch input file not found: {file_path}")
        return []
    from wind_service.utils.docker_loader import get_plain_data

    dataset = get_plain_data(file_path)
    LOGGER.info(f"Batch mode: loaded {len(dataset)} items from {file_path}")
    return dataset, input_path, input_file


def prepare_dataset_filepath(default_path):
    """统一准备数据集，支持单句或批量"""
    input_path = os.getenv("INPUT_PATH", DATA_PATH)
    input_file = os.getenv("INPUT_FILE", default_path)
    os.makedirs(input_path, exist_ok=True)

    file_path = os.path.join(input_path, input_file)
    if not os.path.exists(file_path):
        LOGGER.error(f"Batch input file not found: {file_path}")
        return []

    return input_path, input_file


def prepare_output_file():
    """统一输出文件路径创建"""
    output_path = os.getenv("OUTPUT_PATH", OUTPUT_PATH)
    os.makedirs(output_path, exist_ok=True)
    output_file = os.getenv("OUTPUT_FILE", ReportPath.original_result_file)
    return output_file
