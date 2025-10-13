import logging
import os
from pathlib import Path
from typing import Optional

from sqlmodel import Session, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.db import engine, init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def execute_sql_file(session: Session, sql_file_path: str) -> bool:
    """
    执行 SQL 文件
    
    Args:
        session: 数据库会话
        sql_file_path: SQL 文件路径
        
    Returns:
        bool: 执行是否成功
    """
    try:
        if not os.path.exists(sql_file_path):
            logger.warning(f"SQL 文件不存在: {sql_file_path}")
            return False
            
        logger.info(f"开始执行 SQL 文件: {sql_file_path}")
        
        with open(sql_file_path, 'r', encoding='utf-8') as file:
            sql_content = file.read()
            
        if not sql_content.strip():
            logger.warning(f"SQL 文件为空: {sql_file_path}")
            return False
            
        # 分割 SQL 语句（以分号分隔）
        sql_statements = [stmt.strip() for stmt in sql_content.split(';') if stmt.strip()]
        
        executed_count = 0
        for statement in sql_statements:
            if statement:
                try:
                    session.execute(text(statement))
                    executed_count += 1
                    logger.debug(f"执行 SQL 语句: {statement[:100]}...")
                except SQLAlchemyError as e:
                    logger.error(f"执行 SQL 语句失败: {statement[:100]}... 错误: {e}")
                    # 继续执行其他语句，不中断整个流程
                    continue
                    
        session.commit()
        logger.info(f"SQL 文件执行完成: {sql_file_path}, 成功执行 {executed_count} 条语句")
        return True
        
    except Exception as e:
        logger.error(f"执行 SQL 文件时发生错误: {sql_file_path}, 错误: {e}")
        session.rollback()
        return False


def get_sql_file_path() -> Optional[str]:
    """
    获取要执行的 SQL 文件路径
    
    Returns:
        Optional[str]: SQL 文件路径，如果不存在则返回 None
    """
    # 从环境变量获取 SQL 文件路径
    init_sql_env = os.getenv('INIT_SQL_FILE', '')
    if init_sql_env and os.path.exists(init_sql_env):
        return os.path.abspath(init_sql_env)
    
    # 默认的 init.sql 文件
    default_init_sql = os.path.join(os.path.dirname(__file__), '..', 'init.sql')
    default_init_sql = os.path.abspath(default_init_sql)
    
    if os.path.exists(default_init_sql):
        return default_init_sql
    
    return None


def init() -> None:
    """初始化数据库和初始数据"""
    with Session(engine) as session:
        # 执行原有的初始化逻辑
        logger.info("开始执行数据库初始化...")
        init_db(session)
        logger.info("数据库初始化完成")
        
        # 获取并执行 SQL 文件
        sql_file_path = get_sql_file_path()
        
        if not sql_file_path:
            logger.info("没有找到需要执行的 SQL 文件")
            return
            
        logger.info(f"找到 SQL 文件: {sql_file_path}")
        
        if execute_sql_file(session, sql_file_path):
            logger.info("SQL 文件执行成功")
        else:
            logger.warning("SQL 文件执行失败")


def main() -> None:
    logger.info("开始创建初始数据")
    try:
        init()
        logger.info("初始数据创建完成")
    except Exception as e:
        logger.error(f"创建初始数据时发生错误: {e}")
        raise


if __name__ == "__main__":
    main()
