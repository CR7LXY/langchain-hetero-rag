# ============================================================
# mix_chain.py —— 异构数据融合逻辑
# 用途：并行执行 SQL查询 + 文档向量检索，融合双结果生成统一回答
#   - SQL 查询链路 与 文档 RAG 链路 并行执行（asyncio.gather）
#   - 结果合并传入 LLM 整合回答
#   - 双向溯源：同时标注数据表名称 + 文档名称
# ============================================================

import asyncio
import logging
from typing import Tuple, List, Optional

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from config import RETRIEVAL_TOP_K

logger = logging.getLogger(__name__)

# ==================== 混合整合 Prompt（需求文档固定文案，禁止修改） ====================
MIX_INTEGRATION_PROMPT = ChatPromptTemplate.from_template("""你是售后客服，结合下方【数据库查询结果】和【参考文档】统一回答用户问题，禁止编造信息。

数据库查询结果：{sql_result}

参考文档内容：{doc_context}

用户问题：{question}""")


class MixProcessor:
    """
    异构融合处理器
    并行调度 SQL 查询 + 文档检索，然后融合结果生成统一回答
    """

    def __init__(self, llm, sql_processor, doc_loader):
        """
        初始化融合处理器
        入参：
            llm           —— LangChain ChatModel 实例
            sql_processor —— SQLProcessor 实例（结构化数据查询）
            doc_loader    —— DocLoader 实例（非结构化文档检索）
        """
        self.llm = llm
        self.sql_processor = sql_processor
        self.doc_loader = doc_loader
        self.integration_chain = MIX_INTEGRATION_PROMPT | llm | StrOutputParser()

    async def _run_sql_async(self, question: str, history: str) -> Tuple[str, str]:
        """
        异步执行 SQL 查询（在线程池中运行同步方法）
        入参：question / history
        出参：(sql_answer, sql_source)
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            self.sql_processor.run,
            question,
            history,
        )

    async def _run_doc_search_async(self, question: str) -> Tuple[str, str, List[Document]]:
        """
        异步执行文档向量检索
        入参：question
        出参：(doc_context_text, doc_source, docs_list)
        """
        loop = asyncio.get_running_loop()
        docs, source, best_score = await loop.run_in_executor(
            None,
            self.doc_loader.search_documents,
            question,
            RETRIEVAL_TOP_K,
        )
        # 拼接文档内容
        context = "\n\n---\n\n".join(
            f"[来源：{doc.metadata.get('source', '未知')}]\n{doc.page_content}"
            for doc in docs
        ) if docs else "未检索到相关文档内容"

        return context, source, docs

    def run_sync(self, question: str, conversation_history: str = "") -> Tuple[str, str]:
        """
        同步执行混合链路（封装 asyncio 事件循环）
        入参：
            question             (str) —— 用户问题
            conversation_history (str) —— 对话历史上下文
        出参：
            Tuple[str, str] —— (融合后的完整回答, 双向溯源信息)
        """
        return asyncio.run(self.run(question, conversation_history))

    async def run(self, question: str, conversation_history: str = "") -> Tuple[str, str]:
        """
        异步执行混合链路：并行 SQL + 文档检索 → LLM 融合
        入参：
            question             (str) —— 用户问题
            conversation_history (str) —— 对话历史上下文
        出参：
            Tuple[str, str] —— (融合后的完整回答, 双向溯源信息)
        """
        logger.info(f"Mix 链路启动：问题='{question[:80]}...'")

        # ---- Step 1: 并行执行 SQL查询 + 文档检索（互不阻塞） ----
        sql_task = self._run_sql_async(question, conversation_history)
        doc_task = self._run_doc_search_async(question)

        try:
            (sql_answer, sql_source), (doc_context, doc_source, docs) = await asyncio.gather(
                sql_task, doc_task
            )
        except Exception as e:
            logger.error(f"Mix 并行执行异常：{e}", exc_info=True)
            return "异构查询执行失败，请稍后重试", ""

        logger.info(
            f"Mix 并行完成：SQL结果长度={len(sql_answer)}, 文档片段数={len(docs)}"
        )

        # ---- Step 2: 检查是否两路都有结果 ----
        has_sql = sql_answer and "失败" not in sql_answer and "出错" not in sql_answer
        has_doc = docs and len(docs) > 0

        if not has_sql and not has_doc:
            return "暂无相关信息，请更换问题重试", ""

        # ---- Step 3: LLM 融合双路结果 ----
        try:
            # 提取纯 SQL 答案（去掉溯源信息，溯源会在最后统一附加）
            sql_result_clean = sql_answer if sql_answer else "未查询到相关数据库记录"

            integrated_answer = self.integration_chain.invoke({
                "sql_result": sql_result_clean,
                "doc_context": doc_context if doc_context else "未检索到相关文档内容",
                "question": question,
            })
            integrated_answer = integrated_answer.strip()

        except Exception as e:
            logger.error(f"Mix LLM 融合失败：{e}", exc_info=True)
            # 降级：直接拼接两路结果
            integrated_answer = (
                f"【数据库查询结果】\n{sql_answer}\n\n"
                f"【文档检索结果】\n{doc_context}"
            )

        # ---- Step 4: 构建双向溯源信息 ----
        source_parts = []
        if sql_source:
            # 提取 SQL 溯源中的表名部分
            source_parts.append(f"【数据来源】：{sql_source.replace('【来源】：', '')}")
        if doc_source:
            source_parts.append(f"【文档来源】：{doc_source}")

        combined_source = "  ".join(source_parts) if source_parts else ""

        logger.info(f"Mix 链路完成，溯源：{combined_source}")
        return integrated_answer, combined_source
