
本文件将说明模块本身的用法:
本模块是AI安全靶场的支持模块，包含多种模型的调用方法，对多种任务的攻击、防御和评估手段进行了处理。

# wind_logs
    logger.py 提供日志记录

# utils
    file_path.py 提供支持的模型、数据集的路径索引
    hf_downloader.py hugging_face的模型、数据集下载器
    ms_downloader.py model_scope的模型、数据集下载器

# security
    attack_method文件夹 包含攻击方式的实现
    defend_method文件夹 包含防御方式id实现


# pipeline
    role_prompt_map.py 对话模型的包装

# indicator
    judgement.py 各种指标的计算

# dataset
    loader.py 各种数据集的导入工具
    sentiment文件夹 临时存储情感分析的评价指标

# asset
    dataset_prompt.py 存储一些通用的prompt
    存储一些静态资源

