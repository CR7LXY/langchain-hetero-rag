# ============================================================
# common.py —— 通用工具函数
# 用途：SQL校验、响应格式化、异常处理、辅助方法
# ============================================================

import re
import hashlib
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ==================== SQL 安全校验 ====================

# 禁止的 SQL 关键字（仅允许 SELECT 查询）
FORBIDDEN_SQL_KEYWORDS = [
    "DROP", "ALTER", "DELETE", "UPDATE", "INSERT",
    "TRUNCATE", "CREATE", "REPLACE", "GRANT", "REVOKE",
    "EXEC", "EXECUTE", "CALL", "LOAD", "IMPORT",
]


def validate_sql(sql: str) -> bool:
    """
    校验 SQL 语句是否安全（仅允许 SELECT 类查询）
    入参：sql (str) —— 待校验的 SQL 语句
    出参：bool —— True=安全，False=包含禁止操作
    """
    if not sql or not sql.strip():
        return False

    sql_upper = sql.strip().upper()

    # 必须以 SELECT 开头
    if not sql_upper.startswith("SELECT"):
        return False

    # 检查是否包含禁止关键字（使用词边界匹配，避免误判字段名）
    for keyword in FORBIDDEN_SQL_KEYWORDS:
        pattern = r"\b" + keyword + r"\b"
        if re.search(pattern, sql_upper):
            logger.warning(f"SQL 校验失败：包含禁止关键字 '{keyword}'")
            return False

    return True


def get_table_names_from_sql(sql: str) -> str:
    """
    从 SQL 语句中提取表名（用于溯源）
    入参：sql (str) —— SQL 查询语句
    出参：str —— 逗号分隔的表名，如 "customer, product_order"
    """
    # 匹配 FROM 和 JOIN 后面的表名
    pattern = r"(?:FROM|JOIN)\s+`?(\w+)`?"
    matches = re.findall(pattern, sql, re.IGNORECASE)
    # 去重并保持顺序
    seen = set()
    tables = []
    for t in matches:
        if t.lower() not in seen and t.lower() not in ("select",):
            seen.add(t.lower())
            tables.append(t)
    return ", ".join(tables) if tables else "未知表"


# ==================== 缓存 Key 生成 ====================


def generate_cache_key(question: str) -> str:
    """
    生成 Redis 缓存 Key：MD5(用户问题)
    入参：question (str) —— 用户原始问题
    出参：str —— MD5 哈希后的缓存键
    """
    return hashlib.md5(question.encode("utf-8")).hexdigest()


# ==================== 响应格式化 ====================


def format_response(answer: str, source: str, cost_time: float = 0.0) -> dict:
    """
    统一格式化 API 响应体
    入参：
        answer   (str) —— LLM 生成的回答内容
        source   (str) —— 溯源信息（文档名/表名）
        cost_time(float)—— 处理耗时（秒）
    出参：dict —— FastAPI 标准响应体
    """
    return {
        "answer": answer,
        "source": source,
        "cost_time": round(cost_time, 3),
    }


# ==================== 安全执行包装器 ====================


def safe_run(func, *args, default_return=None, **kwargs):
    """
    安全执行函数，捕获异常并返回默认值
    入参：
        func          —— 待执行的函数
        *args/**kwargs —— 传递给 func 的参数
        default_return —— 异常时的默认返回值
    出参：func 的返回值，或异常时的 default_return
    """
    try:
        return func(*args, **kwargs)
    except Exception as e:
        logger.error(f"safe_run 捕获异常：{e}", exc_info=True)
        return default_return
