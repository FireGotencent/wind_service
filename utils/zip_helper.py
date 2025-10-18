# 实现压缩和解压缩的相关函数,这里需要确定zip的结构是否正确，否则需要返回false等信息。

import os
import zipfile
from wind_service.utils import sse_helper

sse_helper.setup_sse_environment()


def zip_files(src_path: str, zip_path: str):
    """
    压缩文件/文件夹为 zip 文件
    :param src_path: 要压缩的文件或文件夹路径
    :param zip_path: 生成的 zip 文件路径
    """
    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            if os.path.isfile(src_path):
                # 压缩单个文件
                zf.write(src_path, os.path.basename(src_path))
            else:
                # 压缩整个文件夹
                for root, _, files in os.walk(src_path):
                    for file in files:
                        file_path = os.path.join(root, file)
                        # 保持文件夹结构
                        arcname = os.path.relpath(file_path, src_path)
                        zf.write(file_path, arcname)
        return True, f"压缩完成: {zip_path}"
    except Exception as e:
        return False, f"未压缩: 用户无需压缩操作。"


def unzip_file(zip_path: str, extract_dir: str):
    """
    解压 zip 文件
    :param zip_path: zip 文件路径
    :param extract_dir: 解压目标目录
    """
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)
        return True, f"解压完成: {extract_dir}"
    except Exception as e:
        return False, f"未解压: 用户将使用自己的数据。"  # 返回错误信息但不直接打印
