# ============================================================
# sql_chain.py —— 数据库查询、SQL生成与执行
# 用途：处理结构化 MySQL 数据的自然语言查询
#   - 使用 LangChain LCEL 语法实现 NL2SQL
#   - 强制 SELECT-only 安全策略
#   - 查询结果文本格式化
#   - 答案溯源（标注数据来源表名）
# ============================================================

import re
import logging
from typing import Tuple, Optional

from langchain_community.utilities import SQLDatabase
from langchain.chains import create_sql_query_chain
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from utils.common import validate_sql, get_table_names_from_sql

logger = logging.getLogger(__name__)

# ==================== SQL 查询结果格式化 Prompt（固定文案） ====================
# 用于将 SQL 查询结果转换为自然语言回答
SQL_ANSWER_SYSTEM_PROMPT = """你是一个数据分析助手。请根据下方【数据库查询结果】回答用户问题。

规则：
1. 仅使用查询结果中的数据进行回答，严禁编造任何信息
2. 数字要明确、准确，直接给出具体数值
3. 如果查询结果为空或无数据，回答"未查询到相关数据"
4. 回答简洁清晰，使用中文"""

SQL_ANSWER_USER_PROMPT = """用户问题：{question}

执行的SQL：{sql_query}

数据库查询结果：{query_result}

请用自然语言回答用户问题。"""


class SQLProcessor:
    """
    SQL 查询处理器
    将自然语言问题转换为 SQL → 安全校验 → 执行查询 → 格式化回答
    """

    def __init__(self, llm, db_uri: str):
        """
        初始化 SQL 处理器
        入参：
            llm    —— LangChain ChatModel 实例（用于生成 SQL 和格式化回答）
            db_uri (str) —— MySQL 连接 URI，格式：mysql+pymysql://user:pass@host:port/db
        """
        self.llm = llm
        self.db_uri = db_uri
        self.db: Optional[SQLDatabase] = None

        # SQL 生成链（LCEL）：问题 → SQL 语句
        self._write_query_chain = None

        # SQL 执行工具
        self._execute_tool = None

        # 回答格式化链（LCEL）：问题+SQL+结果 → 自然语言回答
        self._answer_prompt = ChatPromptTemplate.from_messages([
            ("system", SQL_ANSWER_SYSTEM_PROMPT),
            ("user", SQL_ANSWER_USER_PROMPT),
        ])
        self._answer_chain = None  # 延迟绑定 llm

    def _ensure_connected(self):
        """确保数据库已连接，若未连接则建立连接"""
        if self.db is None:
            self.db = SQLDatabase.from_uri(self.db_uri)
            logger.info("MySQL 数据库连接已建立")

            # 创建 SQL 生成链
            self._write_query_chain = create_sql_query_chain(self.llm, self.db)

            # 创建 SQL 执行工具
            self._execute_tool = QuerySQLDataBaseTool(db=self.db)

            # 创建回答格式化链
            self._answer_chain = self._answer_prompt | self.llm | StrOutputParser()

    def run(self, question: str, conversation_history: str = "") -> Tuple[str, str]:
        """
        执行完整的 SQL 查询链路：问题 → SQL生成 → 校验 → 执行 → 格式化
        入参：
            question            (str) —— 用户的自然语言问题
            conversation_history(str) —— 多轮对话历史（可选，用于上下文理解）
        出参：
            Tuple[str, str] —— (格式化后的自然语言回答, 数据来源表名)
        """
        self._ensure_connected()

        # ---- Step 1: 自然语言 → SQL ----
        try:
            # 构建带上下文的查询输入
            query_input = {"question": question}
            sql = self._write_query_chain.invoke(query_input)
            logger.info(f"SQL 生成完成：{sql[:200]}...")
        except Exception as e:
            logger.error(f"SQL 生成失败：{e}", exc_info=True)
            return "SQL 查询生成失败，请检查问题描述是否清晰", ""

        # ---- Step 2: SQL 安全校验 ----
        if not validate_sql(sql):
            logger.warning(f"SQL 安全校验不通过：{sql}")
            return "查询请求包含不允许的数据库操作，仅支持数据查询", ""

        # ---- Step 3: 执行 SQL ----
        try:
            raw_result = self._execute_tool.invoke(sql)
            logger.info(f"SQL 执行完成，结果长度：{len(str(raw_result))}")
        except Exception as e:
            logger.error(f"SQL 执行失败：{e}", exc_info=True)
            return f"数据库查询出错：{str(e)}", ""

        # ---- Step 4: 提取溯源表名 ----
        source_tables = get_table_names_from_sql(sql)
        if not source_tables:
            source_tables = "未知表"

        # ---- Step 5: 格式化回答 ----
        try:
            answer = self._answer_chain.invoke({
                "question": question,
                "sql_query": sql,
                "query_result": str(raw_result),
            })
            # 清洗可能的多余空白
            answer = answer.strip()
        except Exception as e:
            logger.error(f"回答格式化失败：{e}", exc_info=True)
            # 降级：直接返回原始查询结果
            answer = f"查询结果：{raw_result}"

        # ---- Step 6: 附加溯源信息 ----
        source = f"【来源】：{source_tables}"

        logger.info(f"SQL 链路完成，溯源：{source}")
        return answer, source
