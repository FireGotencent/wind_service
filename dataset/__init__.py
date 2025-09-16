"""
@Project ：cyber_range_platform_v100
@File    ：__init__.py.py
@IDE     ：PyCharm
@Author  ：Skyrim
@Date    ：2025/7/30 19:46
"""

"""
自定义接收数据集
用户如果想要使用自己定义的数据集,需要提供数据集本身与对应的loader实现
"""

"""
此处提供数据集模板与用户的以下多个运行时文件，可以随时获取。
流程阶段	输出文件
初始推理阶段	original_output.jsonl
对抗推理阶段	adv_output.jsonl
初始评估阶段	original_result.jsonl
对抗评估阶段	adv_result.jsonl
最终对比阶段	final_result.jsonl
训练阶段	loss、精度等训练日志
"""
