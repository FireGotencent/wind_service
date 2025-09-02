'''
@Project ：cyber_range_platform_v100 
@File    ：__init__.py.py
@IDE     ：PyCharm 
@Author  ：Skyrim
@Date    ：2025/7/30 19:49 
'''

"""
运行中动态创建的一些文件
"""

# 提供全局根路径,提供各个文件夹相对根路径的相对寻址,跨平台
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 给出服务层路径
WIND_DIR = os.path.join(ROOT_DIR, 'wind_service')
WIND_LOG_DIR = os.path.join(WIND_DIR, 'wind_logs', 'logs')
WIND_MODEL_DIR = os.path.join(WIND_DIR, 'pipeline', 'model_files')
WIND_DATA_DIR = os.path.join(WIND_DIR, 'dataset')

if __name__ == '__main__':
    print(WIND_LOG_DIR)
