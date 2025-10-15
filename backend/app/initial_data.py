import logging
import os
import re
from pathlib import Path
from typing import Optional, List

from sqlmodel import Session, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.db import engine, init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def parse_postgresql_sql(sql_content: str) -> List[str]:
    """
    解析 PostgreSQL SQL 文件，正确处理 COPY 语句和特殊语法
    
    Args:
        sql_content: SQL 文件内容
        
    Returns:
        List[str]: 解析后的 SQL 语句列表
    """
    statements = []
    current_statement = ""
    in_copy_data = False
    copy_data_lines = []
    
    lines = sql_content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        # 跳过注释和空行
        if not line or line.startswith('--'):
            i += 1
            continue
            
        # 处理 COPY 语句的开始
        if line.upper().startswith('COPY ') and 'FROM stdin;' in line:
            in_copy_data = True
            current_statement += line + '\n'
            i += 1
            continue
            
        # 处理 COPY 数据部分
        if in_copy_data:
            if line == '\\.':
                # COPY 数据结束
                in_copy_data = False
                current_statement += '\n'.join(copy_data_lines) + '\n' + line + '\n'
                copy_data_lines = []
                # 将完整的COPY语句添加到语句列表中
                if current_statement.strip():
                    statements.append(current_statement.strip())
                current_statement = ""
                i += 1
                continue
            else:
                # 收集 COPY 数据行
                copy_data_lines.append(line)
                i += 1
                continue
                
        # 处理 \restrict 和 \unrestrict 命令
        if line.startswith('\\'):
            current_statement += line + '\n'
            i += 1
            continue
            
        # 处理普通 SQL 语句
        current_statement += line + '\n'
        
        # 检查语句是否以分号结束
        if line.endswith(';'):
            if current_statement.strip():
                statements.append(current_statement.strip())
            current_statement = ""
            
        i += 1
    
    # 处理最后一个语句（如果没有以分号结束）
    if current_statement.strip():
        statements.append(current_statement.strip())
        
    return statements


def execute_copy_statement(session: Session, copy_statement: str) -> bool:
    """
    执行 PostgreSQL COPY 语句，将 COPY 转换为 INSERT 语句
    
    Args:
        session: 数据库会话
        copy_statement: COPY 语句
        
    Returns:
        bool: 执行是否成功
    """
    try:
        lines = copy_statement.strip().split('\n')
        if not lines:
            return False
            
        # 解析 COPY 语句
        copy_line = lines[0]
        if not copy_line.upper().startswith('COPY '):
            return False
            
        # 提取表名和列名
        # 格式: COPY public.table_name (col1, col2, ...) FROM stdin;
        import re
        match = re.match(r'COPY\s+([^(]+)\s*\(([^)]+)\)\s+FROM\s+stdin;', copy_line, re.IGNORECASE)
        if not match:
            logger.error(f"无法解析 COPY 语句: {copy_line}")
            return False
            
        table_name = match.group(1).strip()
        columns_str = match.group(2).strip()
        columns = [col.strip().strip('"') for col in columns_str.split(',')]
        
        # 提取数据行
        data_lines = []
        for line in lines[1:]:
            line = line.strip()
            if line == '\\.':
                break
            if line:  # 跳过空行
                data_lines.append(line)
        
        if not data_lines:
            logger.info(f"表 {table_name} 没有数据需要插入")
            return True
            
        # 构建 INSERT 语句（使用 PostgreSQL 风格的占位符）
        # 对列名进行转义，防止 SQL 注入
        escaped_columns = [f'"{col}"' for col in columns]
        placeholders = ', '.join([f':{col}' for col in columns])
        insert_sql = f"INSERT INTO {table_name} ({', '.join(escaped_columns)}) VALUES ({placeholders})"
        
        # 为每行数据使用独立的事务
        inserted_count = 0
        failed_count = 0
        
        for data_line in data_lines:
            # 使用更精确的制表符分割
            values = data_line.split('\t')
            if len(values) != len(columns):
                logger.warning(f"数据行列数不匹配: 期望 {len(columns)}, 实际 {len(values)}")
                logger.warning(f"数据行: {data_line[:200]}...")
                failed_count += 1
                continue
                
            # 处理 NULL 值 (\N) 和数据类型转换
            processed_values = []
            for i, value in enumerate(values):
                if value == '\\N':
                    processed_values.append(None)
                else:
                    # 尝试进行基本的数据类型转换
                    processed_values.append(convert_value(value, columns[i]))
            
            # 为每行数据使用独立的事务
            try:
                session.begin()
                # 将值转换为字典格式，键为列名
                params = dict(zip(columns, processed_values))
                
                # 处理JSON字段 - 将Python对象转换为JSON字符串
                for key, value in params.items():
                    if isinstance(value, (list, dict)):
                        import json
                        params[key] = json.dumps(value)
                
                session.execute(text(insert_sql), params)
                session.commit()
                inserted_count += 1
            except Exception as e:
                session.rollback()
                logger.error(f"插入数据失败: {data_line[:100]}... 错误: {e}")
                failed_count += 1
                continue
                
        logger.info(f"成功处理表 {table_name} 的 {inserted_count}/{len(data_lines)} 行数据，失败 {failed_count} 行")
        return True
        
    except Exception as e:
        logger.error(f"执行 COPY 语句时发生错误: {e}")
        return False


def convert_value(value: str, column_name: str) -> any:
    """
    根据列名和值进行基本的数据类型转换
    
    Args:
        value: 原始值
        column_name: 列名
        
    Returns:
        转换后的值
    """
    if not value or value == '\\N':
        return None
        
    # 根据列名进行类型推断
    column_lower = column_name.lower()
    
    # 时间戳字段
    if any(keyword in column_lower for keyword in ['created_at', 'updated_at', 'started_at', 'stopped_at']):
        try:
            from datetime import datetime
            # 尝试解析时间戳
            return datetime.fromisoformat(value.replace(' ', 'T'))
        except:
            return value
    
    # JSON 字段
    if any(keyword in column_lower for keyword in ['tags', 'command', 'volume_mappings', 'port_mappings', 'device_mappings', 'environment_variables']):
        try:
            import json
            # 如果值看起来像JSON数组或对象，尝试解析
            if value.startswith('[') or value.startswith('{'):
                return json.loads(value)
            else:
                # 如果不是JSON格式，返回原值
                return value
        except:
            return value
    
    # 布尔字段
    if any(keyword in column_lower for keyword in ['is_active', 'is_superuser', 'gpu_enabled']):
        return value.lower() in ('true', 't', '1', 'yes')
    
    # 数字字段
    if any(keyword in column_lower for keyword in ['file_size', 'cpu_shares']):
        try:
            return int(value)
        except:
            return value
    
    # 默认返回字符串
    return value


def execute_single_statement(session: Session, statement: str) -> bool:
    """
    在独立事务中执行单个 SQL 语句
    
    Args:
        session: 数据库会话
        statement: SQL 语句
        
    Returns:
        bool: 执行是否成功
    """
    try:
        session.execute(text(statement))
        session.commit()
        return True
    except SQLAlchemyError as e:
        error_msg = str(e)
        # 检查是否是"已存在"类型的错误，这些错误可以忽略
        if any(keyword in error_msg.lower() for keyword in [
            'already exists', 'duplicate', 'multiple primary keys'
        ]):
            logger.info(f"跳过已存在的对象: {statement[:100]}...")
            session.rollback()
            return True  # 返回True表示"成功"，因为对象已存在是预期情况
        else:
            logger.error(f"执行 SQL 语句失败: {statement[:100]}... 错误: {e}")
            session.rollback()
            return False


def execute_sql_file(session: Session, sql_file_path: str) -> bool:
    """
    执行 PostgreSQL SQL 文件
    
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
            
        logger.info(f"开始执行 PostgreSQL SQL 文件: {sql_file_path}")
        
        with open(sql_file_path, 'r', encoding='utf-8') as file:
            sql_content = file.read()
            
        if not sql_content.strip():
            logger.warning(f"SQL 文件为空: {sql_file_path}")
            return False
            
        # 使用专门的 PostgreSQL 解析器
        sql_statements = parse_postgresql_sql(sql_content)
        
        # 调试：打印解析出的语句数量
        logger.info(f"解析出 {len(sql_statements)} 条 SQL 语句")
        copy_statements = [s for s in sql_statements if s.upper().startswith('COPY ') and 'FROM stdin;' in s]
        logger.info(f"其中包含 {len(copy_statements)} 条 COPY 语句")
        
        # 调试：打印所有COPY语句的前100个字符
        for i, copy_stmt in enumerate(copy_statements):
            logger.info(f"COPY语句 {i+1}: {copy_stmt[:100]}...")
        
        executed_count = 0
        skipped_count = 0
        copy_count = 0
        failed_count = 0
        
        for statement in sql_statements:
            if not statement.strip():
                continue
                
            # 跳过一些不需要执行的语句
            if (statement.startswith('\\') or 
                statement.startswith('SET ') or
                statement.startswith('SELECT pg_catalog') or
                statement.startswith('COMMENT ON EXTENSION')):
                skipped_count += 1
                logger.debug(f"跳过语句: {statement[:50]}...")
                continue
                
            # 处理 COPY 语句
            if statement.upper().startswith('COPY ') and 'FROM stdin;' in statement:
                if execute_copy_statement(session, statement):
                    copy_count += 1
                    logger.debug(f"成功处理 COPY 语句: {statement[:100]}...")
                else:
                    failed_count += 1
                    logger.error(f"处理 COPY 语句失败: {statement[:100]}...")
                continue
                
            # 在独立事务中执行每个 SQL 语句
            if execute_single_statement(session, statement):
                executed_count += 1
                logger.debug(f"执行 SQL 语句: {statement[:100]}...")
            else:
                failed_count += 1
                logger.error(f"SQL 语句执行失败: {statement[:100]}...")
                    
        logger.info(f"PostgreSQL SQL 文件执行完成: {sql_file_path}")
        logger.info(f"成功执行 {executed_count} 条 SQL 语句，处理 {copy_count} 个 COPY 语句，跳过 {skipped_count} 条语句，失败 {failed_count} 条语句")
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
            logger.warning(" 文件执行失败")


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
