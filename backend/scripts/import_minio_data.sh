#!/bin/bash

set -e
set -x

# MinIO 配置
MINIO_ENDPOINT="${MINIO_ENDPOINT:-http://minio:9000}"
MINIO_ACCESS_KEY="${MINIO_ACCESS_KEY:-minioadmin}"
MINIO_SECRET_KEY="${MINIO_SECRET_KEY:-minioadmin}"
MINIO_ALIAS="${MINIO_ALIAS:-minio-local}"

echo "MinIO 配置信息:"
echo "  Endpoint: $MINIO_ENDPOINT"
echo "  Access Key: $MINIO_ACCESS_KEY"
echo "  Secret Key: ${MINIO_SECRET_KEY:0:8}..."  # 只显示前8位，保护隐私
echo "  Alias: $MINIO_ALIAS"

# 数据文件配置
MINIO_DATA_DIR="${MINIO_DATA_DIR:-/app/data}"
MINIO_BUCKET_NAME="${MINIO_BUCKET_NAME:-default-bucket}"

echo "开始导入 MinIO 数据..."

# 检查数据目录是否存在
if [ ! -d "$MINIO_DATA_DIR" ]; then
    echo "警告: MinIO 数据目录不存在: $MINIO_DATA_DIR"
    echo "跳过 MinIO 数据导入"
    exit 0
fi

# 查找所有 tar 文件
TAR_FILES=$(find "$MINIO_DATA_DIR" -name "*.tar" -type f 2>/dev/null)

if [ -z "$TAR_FILES" ]; then
    echo "警告: 在 $MINIO_DATA_DIR 目录中没有找到 tar 文件"
    echo "跳过 MinIO 数据导入"
    exit 0
fi

# 统计找到的文件数量
TAR_COUNT=$(echo "$TAR_FILES" | wc -l)
echo "找到 $TAR_COUNT 个 tar 文件:"
echo "$TAR_FILES"

# 等待 MinIO 服务启动
echo "等待 MinIO 服务启动..."
max_attempts=30
attempt=1

while [ $attempt -le $max_attempts ]; do
    echo "尝试连接 MinIO 服务... (尝试 $attempt/$max_attempts)"
    echo "测试端点: $MINIO_ENDPOINT/minio/health/live"
    
    if curl -f -s "$MINIO_ENDPOINT/minio/health/live" > /dev/null 2>&1; then
        echo "✓ MinIO 服务已启动"
        break
    fi
    
    echo "等待 MinIO 服务启动... (尝试 $attempt/$max_attempts)"
    sleep 3
    attempt=$((attempt + 1))
done

if [ $attempt -gt $max_attempts ]; then
    echo "✗ 错误: MinIO 服务启动超时"
    echo "请检查:"
    echo "  1. MinIO 服务是否正在运行"
    echo "  2. 网络连接是否正常"
    echo "  3. 端点地址是否正确: $MINIO_ENDPOINT"
    exit 1
fi

# 配置 MinIO 客户端
echo "配置 MinIO 客户端..."
echo "执行命令: mc alias set $MINIO_ALIAS $MINIO_ENDPOINT $MINIO_ACCESS_KEY [SECRET_KEY]"

if ! mc alias set "$MINIO_ALIAS" "$MINIO_ENDPOINT" "$MINIO_ACCESS_KEY" "$MINIO_SECRET_KEY"; then
    echo "✗ 错误: 配置 MinIO 客户端失败"
    echo "请检查:"
    echo "  1. MinIO 访问凭据是否正确"
    echo "  2. 网络连接是否正常"
    echo "  3. MinIO 服务是否完全启动"
    exit 1
fi

# 检查连接
echo "测试 MinIO 连接..."
if ! mc admin info "$MINIO_ALIAS" > /dev/null 2>&1; then
    echo "✗ 错误: 无法连接到 MinIO 服务"
    echo "请检查:"
    echo "  1. MinIO 访问凭据是否正确"
    echo "  2. 网络连接是否正常"
    echo "  3. MinIO 服务是否完全启动"
    echo "  4. 防火墙设置"
    exit 1
fi

echo "✓ MinIO 连接成功"

# 创建存储桶（如果不存在）
echo "检查并创建存储桶: $MINIO_BUCKET_NAME"
if ! mc ls "$MINIO_ALIAS/$MINIO_BUCKET_NAME" > /dev/null 2>&1; then
    echo "存储桶不存在，正在创建: $MINIO_BUCKET_NAME"
    if mc mb "$MINIO_ALIAS/$MINIO_BUCKET_NAME"; then
        echo "✓ 存储桶创建成功: $MINIO_BUCKET_NAME"
    else
        echo "✗ 错误: 无法创建存储桶: $MINIO_BUCKET_NAME"
        exit 1
    fi
else
    echo "✓ 存储桶已存在: $MINIO_BUCKET_NAME"
fi

# 创建临时目录用于解压数据
TEMP_DIR="/tmp/minio-import-$$"
mkdir -p "$TEMP_DIR"

# 处理每个 tar.gz 文件
imported_count=0
failed_count=0

echo "$TAR_FILES" | while IFS= read -r tar_file; do
    if [ -z "$tar_file" ]; then
        continue
    fi
    
    echo "正在处理文件: $tar_file"
    
    # 为每个文件创建子目录
    file_basename=$(basename "$tar_file" .tar)
    file_temp_dir="$TEMP_DIR/$file_basename"
    mkdir -p "$file_temp_dir"
    
    # 解压文件
    echo "解压 $tar_file 到 $file_temp_dir"
    if tar -xf "$tar_file" -C "$file_temp_dir"; then
        echo "解压成功: $tar_file"
        
        # 检查解压后的内容
        if [ -d "$file_temp_dir" ] && [ -n "$(ls -A "$file_temp_dir" 2>/dev/null)" ]; then
            echo "开始导入 $tar_file 的数据到 MinIO..."
            
            # 导入数据到 MinIO
            if mc mirror "$file_temp_dir" "$MINIO_ALIAS/$MINIO_BUCKET_NAME" --overwrite; then
                echo "✓ $tar_file 导入成功"
                imported_count=$((imported_count + 1))
            else
                echo "✗ $tar_file 导入失败"
                failed_count=$((failed_count + 1))
            fi
        else
            echo "✗ $tar_file 解压后目录为空"
            failed_count=$((failed_count + 1))
        fi
    else
        echo "✗ $tar_file 解压失败"
        failed_count=$((failed_count + 1))
    fi
    
    # 清理当前文件的临时目录
    rm -rf "$file_temp_dir"
done

# 清理临时目录
rm -rf "$TEMP_DIR"

echo "MinIO 数据导入完成"
echo "成功导入: $imported_count 个文件"
echo "导入失败: $failed_count 个文件"

# 显示导入的数据概览
echo "导入的数据概览:"
mc ls "$MINIO_ALIAS/$MINIO_BUCKET_NAME" --recursive | head -20

echo "MinIO 数据导入脚本执行完成"
