# ============================================================
# router.py —— 问题路由分类模块
# 用途：使用 LLM 判断用户问题类型，分流至 doc / sql / mix 三大链路
#   - 路由 Prompt 为需求文档固定文案，不可修改
#   - LLM 输出仅限三个单词之一：doc / sql / mix
#   - 异常兜底：非预期结果统一返回 "none"
# ============================================================

import logging
from typing import Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from config import ROUTE_DOC, ROUTE_SQL, ROUTE_MIX, VALID_ROUTES

logger = logging.getLogger(__name__)

# ==================== 路由分类 Prompt（需求文档固定文案，禁止修改） ====================
ROUTER_PROMPT_TEMPLATE = """请你对用户问题进行分类，只返回三个结果之一：doc / sql / mix

规则：
1. 只问设备故障、维修、使用说明 → 返回 doc
2. 只问客户、订单、工单、库存、统计数据 → 返回 sql
3. 同时需要查数据+查文档内容 → 返回 mix

不要解释、不要多余文字、不要标点，仅输出单个单词。

用户问题：{question}"""


class QuestionRouter:
    """
    问题路由器
    使用 LLM 对用户问题进行三分类：doc（文档类）/ sql（数据类）/ mix（混合类）
    """

    def __init__(self, llm):
        """
        初始化路由器
        入参：llm —— LangChain ChatModel 实例（建议使用低温度参数以提高分类稳定性）
        """
        self.llm = llm
        self.prompt = ChatPromptTemplate.from_template(ROUTER_PROMPT_TEMPLATE)
        self.chain = self.prompt | self.llm | StrOutputParser()

    def classify(self, question: str) -> str:
        """
        对用户问题进行分类
        入参：question (str) —— 用户原始问题文本
        出参：str —— 分类结果，"doc" / "sql" / "mix" / "none"（异常兜底）
        """
        if not question or not question.strip():
            logger.warning("收到空问题，返回 none")
            return "none"

        try:
            # 调用 LLM 进行分类
            raw_result = self.chain.invoke({"question": question.strip()})

            # 清洗结果：去除空白、标点、换行，转小写
            cleaned = raw_result.strip().lower()
            # 去除可能的标点符号（如 "doc." → "doc"）
            cleaned = cleaned.rstrip(".,;:!?。，；：！？")

            logger.info(f"路由分类：问题='{question[:80]}...' → 原始='{raw_result.strip()}' → 清洗后='{cleaned}'")

            # 校验结果是否在有效范围内
            if cleaned in VALID_ROUTES:
                return cleaned
            else:
                logger.warning(f"路由返回非预期结果：'{cleaned}'，降级为 none")
                return "none"

        except Exception as e:
            logger.error(f"路由分类失败：{e}", exc_info=True)
            return "none"
