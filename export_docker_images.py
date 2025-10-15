#!/usr/bin/env python3
"""
Docker 镜像批量导出工具 - 简化版

功能：从数据库读取镜像信息并导出到 ./data 目录
"""

import json
import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def connect_database():
    """连接数据库"""
    try:
        conn = psycopg2.connect(
            host=os.getenv('POSTGRES_SERVER', 'localhost'),
            port=os.getenv('POSTGRES_PORT', '93'),
            database=os.getenv('POSTGRES_DB', 'app'),
            user=os.getenv('POSTGRES_USER', 'postgres'),
            password=os.getenv('POSTGRES_PASSWORD', 'changethis')
        )
        logger.info("数据库连接成功")
        return conn
    except Exception as e:
        logger.error(f"数据库连接失败: {e}")
        sys.exit(1)


def get_docker_images(conn):
    """从数据库获取 Docker 镜像信息"""
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("""
                SELECT id, created_at, updated_at, image_id, tags
                FROM dockerimage
                ORDER BY created_at DESC
            """)
            
            images = cursor.fetchall()
            logger.info(f"从数据库获取到 {len(images)} 个镜像信息")
            
            result = []
            for img in images:
                # 处理 tags 字段，可能是字符串或已经是列表
                if img['tags']:
                    if isinstance(img['tags'], str):
                        tags = json.loads(img['tags'])
                    else:
                        tags = img['tags']  # 已经是列表或其他对象
                else:
                    tags = []
                
                result.append({
                    'id': img['id'],
                    'image_id': img['image_id'],
                    'tags': tags
                })
            
            return result
    except Exception as e:
        logger.error(f"获取镜像信息失败: {e}")
        sys.exit(1)


def check_image_exists(image_name):
    """检查 Docker 镜像是否存在"""
    try:
        result = subprocess.run(['docker', 'images', '-q', image_name], 
                              capture_output=True, text=True, check=True)
        return bool(result.stdout.strip())
    except:
        return False


def export_image(image_name, output_file):
    """导出单个 Docker 镜像"""
    try:
        logger.info(f"正在导出镜像: {image_name}")
        
        cmd = ['docker', 'save', '-o', str(output_file), image_name]
        subprocess.run(cmd, check=True, capture_output=True)
        
        if output_file.exists() and output_file.stat().st_size > 0:
            file_size = output_file.stat().st_size / (1024 * 1024)
            logger.info(f"✓ 导出成功: {image_name} ({file_size:.2f} MB)")
            return True
        else:
            logger.error(f"✗ 导出失败: {image_name}")
            return False
    except Exception as e:
        logger.error(f"✗ 导出失败: {image_name} - {e}")
        return False


def main():
    """主函数"""
    # 创建输出目录
    output_dir = Path("./data")
    output_dir.mkdir(exist_ok=True)
    
    # 连接数据库
    conn = connect_database()
    
    try:
        # 获取镜像信息
        images = get_docker_images(conn)
        
        if not images:
            logger.warning("数据库中没有找到镜像信息")
            return
        
        # 统计信息
        total = len(images)
        exported = 0
        skipped = 0
        failed = 0
        
        logger.info(f"开始导出 {total} 个镜像...")
        
        # 导出镜像
        for i, img_info in enumerate(images, 1):
            logger.info(f"[{i}/{total}] 处理镜像: {img_info['id']}")
            
            # 获取镜像名称
            image_name = None
            for tag in img_info['tags']:
                if 'latest' in tag:
                    image_name = tag
                    break
            
            if not image_name and img_info['tags']:
                image_name = img_info['tags'][0]
            
            if not image_name:
                logger.warning(f"跳过镜像 {img_info['id']}: 没有有效标签")
                skipped += 1
                continue
            
            # 检查镜像是否存在
            if not check_image_exists(image_name):
                logger.warning(f"跳过镜像 {image_name}: 本地不存在")
                skipped += 1
                continue
            
            # 生成输出文件名
            safe_name = image_name.replace('/', '_').replace(':', '_')
            output_file = output_dir / f"{safe_name}.tar"
            
            # 导出镜像
            if export_image(image_name, output_file):
                exported += 1
            else:
                failed += 1
        
        # 打印结果
        print("\n" + "="*50)
        print("导出完成")
        print("="*50)
        print(f"总计镜像: {total}")
        print(f"成功导出: {exported}")
        print(f"跳过镜像: {skipped}")
        print(f"导出失败: {failed}")
        print(f"输出目录: {output_dir.absolute()}")
        print("="*50)
        
    finally:
        conn.close()


if __name__ == '__main__':
    main()
