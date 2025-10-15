#!/bin/bash

# Dockerfiles批量构建脚本
# 用于快速打包dockerfiles目录下的所有Dockerfile

# 配置变量
DOCKERFILES_DIR="./dockerfiles"  # Dockerfile所在目录
TAG_PREFIX="wind-service"               # 镜像标签前缀
DEFAULT_TAG="latest"             # 默认标签版本

# 检查dockerfiles目录是否存在
if [ ! -d "$DOCKERFILES_DIR" ]; then
    echo "错误: 目录 $DOCKERFILES_DIR 不存在!"
    exit 1
fi

# 检查docker是否可用
if ! command -v docker &> /dev/null; then
    echo "错误: 未找到docker命令，请确保已安装Docker并配置正确"
    exit 1
fi

# 检查docker daemon是否运行
if ! docker info &> /dev/null; then
    echo "错误: Docker daemon未运行，请启动Docker服务"
    exit 1
fi

# 遍历目录下的所有Dockerfile
echo "开始构建 $DOCKERFILES_DIR 目录下的Docker镜像..."
echo "----------------------------------------"

find "$DOCKERFILES_DIR" -type f -name "*.dockerfile" | while read -r dockerfile; do
    # 提取文件名（不含路径和扩展名）作为镜像名
    filename=$(basename "$dockerfile" .dockerfile)
    
    # 将文件名中的下划线替换为中划线
    filename=${filename//_/-}
    
    # 构建镜像标签
    image_tag="${TAG_PREFIX}-${filename}:${DEFAULT_TAG}"
    
    # 显示当前构建信息
    echo "正在构建: $image_tag"
    echo "使用Dockerfile: $dockerfile"
    
    # 构建镜像
    if docker build -f "$dockerfile" -t "$image_tag" .; then
        echo "成功构建: $image_tag"
    else
        echo "构建失败: $image_tag"
        # 可选：如果希望一个失败就停止所有构建，取消下面这行的注释
        # exit 1
    fi
    
    echo "----------------------------------------"
done

echo "所有Dockerfile处理完毕"
    