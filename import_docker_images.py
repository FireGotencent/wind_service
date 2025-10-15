#!/usr/bin/env python3
"""
Docker 镜像批量导入工具 - 简化版

功能：从 ./data 目录读取 tar 文件并导入到 Docker
"""

import json
import logging
import os
import subprocess
import sys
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
            port=os.getenv('POSTGRES_PORT', '5432'),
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
                SELECT id, image_id, tags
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


def find_tar_files():
    """扫描 /data 目录中的 tar 文件"""
    data_dir = Path("./data")
    tar_files = {}
    
    if not data_dir.exists():
        logger.warning("数据目录不存在: ./data")
        return tar_files
    
    for tar_file in data_dir.glob("*.tar"):
        # 从文件名推断镜像名称
        file_name = tar_file.stem
        image_name = convert_filename_to_image_name(file_name)
        
        if image_name:
            tar_files[image_name] = tar_file
            logger.debug(f"找到镜像文件: {image_name} -> {tar_file}")
    
    logger.info(f"在 ./data 目录中找到 {len(tar_files)} 个 tar 文件")
    return tar_files


def convert_filename_to_image_name(filename):
    """将文件名转换为镜像名称"""
    try:
        # 处理常见的文件名模式
        # local_llm_server_v0.9 -> local_llm:server_v0.9
        # wind-service-attack-text_latest -> wind-service-attack-text:latest
        
        if '_' in filename:
            parts = filename.split('_')
            if len(parts) >= 3:
                # 对于 local_llm_server_v0.9 这种格式
                # 取前两部分作为镜像名，后面的作为标签
                name = '_'.join(parts[:2])  # local_llm
                tag = '_'.join(parts[2:])   # server_v0.9
                return f"{name}:{tag}"
            elif len(parts) == 2:
                # 对于 wind-service-attack-text_latest 这种格式
                name = parts[0]
                tag = parts[1]
                return f"{name}:{tag}"
        
        return filename
    except:
        return None


def check_image_exists(image_name):
    """检查 Docker 镜像是否已存在"""
    try:
        result = subprocess.run(['docker', 'images', '-q', image_name], 
                              capture_output=True, text=True, check=True)
        return bool(result.stdout.strip())
    except:
        return False


def import_image(tar_file, expected_tags=None):
    """导入单个 Docker 镜像"""
    try:
        logger.info(f"正在导入镜像文件: {tar_file}")
        
        # 使用 docker load 命令导入镜像
        cmd = ['docker', 'load', '-i', str(tar_file)]
        process = subprocess.run(cmd, capture_output=True, text=True, check=True)
        
        # 解析导入结果
        imported_images = []
        output_lines = process.stdout.strip().split('\n')
        for line in output_lines:
            if 'Loaded image:' in line:
                image_name = line.split('Loaded image:')[-1].strip()
                imported_images.append(image_name)
                logger.info(f"✓ 镜像导入成功: {image_name}")
        
        if imported_images:
            # 如果提供了期望标签，尝试重新标记镜像
            if expected_tags:
                retag_images(imported_images, expected_tags)
            
            file_size_mb = tar_file.stat().st_size / (1024 * 1024)
            logger.info(f"✓ 镜像文件导入完成: {tar_file.name} ({file_size_mb:.2f} MB)")
            return True
        else:
            logger.error(f"✗ 镜像导入失败: {tar_file.name}")
            return False
            
    except Exception as e:
        logger.error(f"✗ 镜像导入失败: {tar_file.name} - {e}")
        return False


def retag_images(imported_images, expected_tags):
    """重新标记导入的镜像"""
    if not imported_images or not expected_tags:
        return
    
    base_image = imported_images[0]
    
    for tag in expected_tags:
        try:
            if not check_image_exists(tag):
                cmd = ['docker', 'tag', base_image, tag]
                subprocess.run(cmd, check=True, capture_output=True)
                logger.info(f"✓ 创建镜像标签: {tag}")
            else:
                logger.info(f"镜像标签已存在: {tag}")
        except:
            logger.warning(f"创建标签失败: {tag}")


def match_images_with_files(images, tar_files):
    """匹配数据库镜像信息与本地 tar 文件"""
    matches = []
    
    for img_info in images:
        match_info = {
            'db_info': img_info,
            'tar_file': None,
            'match_type': 'none'
        }
        
        # 尝试匹配标签
        for tag in img_info['tags']:
            if tag in tar_files:
                match_info['tar_file'] = tar_files[tag]
                match_info['match_type'] = 'exact_tag'
                break
        
        # 如果没有精确匹配，尝试模糊匹配
        if match_info['tar_file'] is None:
            for tag in img_info['tags']:
                for file_image_name, tar_file in tar_files.items():
                    if is_similar_image(tag, file_image_name):
                        match_info['tar_file'] = tar_file
                        match_info['match_type'] = 'similar'
                        break
                if match_info['tar_file']:
                    break
        
        matches.append(match_info)
    
    return matches


def is_similar_image(tag1, tag2):
    """判断两个镜像名称是否相似"""
    name1 = tag1.split(':')[0].split('/')[-1]
    name2 = tag2.split(':')[0].split('/')[-1]
    return name1.lower() == name2.lower()


def main():
    """主函数"""
    # 连接数据库
    conn = connect_database()
    
    try:
        # 获取镜像信息
        images = get_docker_images(conn)
        
        if not images:
            logger.warning("数据库中没有找到镜像信息")
            return
        
        # 查找 tar 文件
        tar_files = find_tar_files()
        
        if not tar_files:
            logger.warning("在 ./data 目录中没有找到 tar 文件")
            return
        
        # 匹配镜像与文件
        matches = match_images_with_files(images, tar_files)
        
        # 打印匹配结果
        print("\n镜像匹配结果:")
        print("-" * 60)
        for i, match in enumerate(matches, 1):
            db_info = match['db_info']
            tar_file = match['tar_file']
            match_type = match['match_type']
            
            tags_str = ', '.join(db_info['tags']) if db_info['tags'] else '无标签'
            file_str = tar_file.name if tar_file else '未找到文件'
            
            print(f"{i:2d}. ID: {db_info['id']}")
            print(f"    标签: {tags_str}")
            print(f"    文件: {file_str}")
            print(f"    匹配: {match_type}")
            print()
        
        # 统计信息
        total = len(matches)
        imported = 0
        skipped = 0
        failed = 0
        already_exists = 0
        
        logger.info(f"开始批量导入 {total} 个镜像...")
        
        # 导入镜像
        for i, match in enumerate(matches, 1):
            db_info = match['db_info']
            tar_file = match['tar_file']
            
            logger.info(f"[{i}/{total}] 处理镜像: {db_info['id']}")
            
            if tar_file is None:
                logger.warning(f"跳过镜像 {db_info['id']}: 没有找到对应的 tar 文件")
                skipped += 1
                continue
            
            # 检查镜像是否已存在
            image_exists = False
            for tag in db_info['tags']:
                if check_image_exists(tag):
                    image_exists = True
                    break
            
            if image_exists:
                logger.info(f"跳过镜像 {db_info['id']}: 镜像已存在")
                already_exists += 1
                continue
            
            # 导入镜像
            if import_image(tar_file, db_info['tags']):
                imported += 1
            else:
                failed += 1
        
        # 打印结果
        print("\n" + "="*50)
        print("导入完成")
        print("="*50)
        print(f"总计镜像: {total}")
        print(f"成功导入: {imported}")
        print(f"已存在镜像: {already_exists}")
        print(f"跳过镜像: {skipped}")
        print(f"导入失败: {failed}")
        print("="*50)
        
    finally:
        conn.close()


if __name__ == '__main__':
    main()
