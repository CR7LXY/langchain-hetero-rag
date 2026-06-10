# ============================================================
# main_fastapi.py —— FastAPI 后端服务入口
# 用途：提供 RESTful API 接口，编排完整的问答处理流程
# 接口列表：
#   POST /api/chat     —— 智能问答接口
#   POST /api/reset    —— 会话重置接口
#   POST /api/reindex  —— 文档重新索引接口
# ============================================================

import time
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# LangChain 相关
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# 项目模块
from config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    LLM_TEMPERATURE,
    ROUTER_TEMPERATURE,
    MYSQL_URI,
    ROUTE_DOC,
    ROUTE_SQL,
    ROUTE_MIX,
    SIMILARITY_THRESHOLD,
    FASTAPI_HOST,
    FASTAPI_PORT,
)
from modules.doc_loader import DocLoader
from modules.sql_chain import SQLProcessor
from modules.router import QuestionRouter
from modules.chat_memory import ChatMemoryManager
from modules.cache_redis import RedisCache
from modules.mix_chain import MixProcessor
from utils.common import format_response

# ==================== 日志配置 ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main_fastapi")

# ==================== RAG 文档问答 Prompt（需求文档固定文案，禁止修改） ====================
RAG_ANSWER_PROMPT = ChatPromptTemplate.from_template("""你是设备售后工程师，请根据下方参考文档回答用户问题，严禁编造内容，只使用参考文档信息作答。

参考文档：{context}

用户问题：{question}""")

# ==================== 全局服务实例（应用启动时初始化） ====================
router_llm: Optional[ChatOpenAI] = None       # 路由分类专用 LLM（temperature=0）
default_llm: Optional[ChatOpenAI] = None      # 通用问答 LLM（temperature=0.3）
doc_loader: Optional[DocLoader] = None         # 文档加载与检索
sql_processor: Optional[SQLProcessor] = None   # SQL 查询处理
question_router: Optional[QuestionRouter] = None  # 问题路由器
memory_manager: Optional[ChatMemoryManager] = None  # 对话记忆管理
redis_cache: Optional[RedisCache] = None       # Redis 缓存
mix_processor: Optional[MixProcessor] = None   # 异构融合处理


# ==================== Pydantic 请求/响应模型 ====================

class ChatRequest(BaseModel):
    """问答接口请求体"""
    query: str = Field(..., description="用户问题", min_length=1)
    session_id: str = Field(..., description="会话唯一ID（字符串）", min_length=1)


class ChatResponse(BaseModel):
    """问答接口响应体"""
    answer: str = Field(..., description="最终回答内容")
    source: str = Field(default="", description="溯源信息")
    cost_time: float = Field(default=0.0, description="耗时(秒)")


class ResetRequest(BaseModel):
    """会话重置接口请求体"""
    session_id: str = Field(..., description="会话ID")


class ReindexResponse(BaseModel):
    """文档重新索引接口响应体"""
    success: bool
    message: str


# ==================== 应用生命周期 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI 应用生命周期管理
    启动时初始化所有服务组件，关闭时清理资源
    """
    global router_llm, default_llm, doc_loader, sql_processor
    global question_router, memory_manager, redis_cache, mix_processor

    logger.info("=" * 50)
    logger.info("正在启动设备售后异构数据智能问答系统...")
    logger.info("=" * 50)

    # ---- 1. 初始化 LLM 实例 ----
    logger.info("初始化 LLM 连接（DeepSeek）...")
    router_llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=ROUTER_TEMPERATURE,  # 路由分类使用低温度
    )
    default_llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=LLM_TEMPERATURE,  # 问答生成使用默认温度
    )
    logger.info(f"LLM 初始化完成：model={LLM_MODEL}, base_url={LLM_BASE_URL}")

    # ---- 2. 初始化文档加载器（含嵌入模型） ----
    logger.info("初始化文档加载器 & 嵌入模型...")
    doc_loader = DocLoader()
    # 尝试连接已有 Milvus 集合；若不存在则后续通过 /api/reindex 创建
    doc_loader.connect_vector_store()
    logger.info("文档加载器初始化完成")

    # ---- 3. 初始化 SQL 处理器 ----
    logger.info("初始化 SQL 处理器...")
    sql_processor = SQLProcessor(llm=default_llm, db_uri=MYSQL_URI)
    logger.info("SQL 处理器初始化完成")

    # ---- 4. 初始化问题路由器 ----
    logger.info("初始化问题路由器...")
    question_router = QuestionRouter(llm=router_llm)
    logger.info("问题路由器初始化完成")

    # ---- 5. 初始化对话记忆管理器 ----
    memory_manager = ChatMemoryManager()
    logger.info("对话记忆管理器初始化完成")

    # ---- 6. 初始化 Redis 缓存 ----
    redis_cache = RedisCache()
    if redis_cache.available:
        logger.info("Redis 缓存就绪")
    else:
        logger.warning("Redis 不可用，缓存功能已禁用")

    # ---- 7. 初始化异构融合处理器 ----
    mix_processor = MixProcessor(
        llm=default_llm,
        sql_processor=sql_processor,
        doc_loader=doc_loader,
    )
    logger.info("异构融合处理器初始化完成")

    logger.info("=" * 50)
    logger.info("系统启动完成！所有服务组件已就绪")
    logger.info(f"API 地址：http://{FASTAPI_HOST}:{FASTAPI_PORT}")
    logger.info(f"API 文档：http://{FASTAPI_HOST}:{FASTAPI_PORT}/docs")
    logger.info("=" * 50)

    yield  # 应用运行中...

    # 关闭时清理
    logger.info("系统正在关闭...")


# ==================== FastAPI 应用实例 ====================

app = FastAPI(
    title="设备售后异构数据智能问答系统",
    description="基于 LangChain 的 MySQL+文档异构融合 RAG 售后智能问答系统",
    version="1.0.0",
    lifespan=lifespan,
)

# 允许跨域（供 Streamlit 前端调用）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== API 接口实现 ====================

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    智能问答接口
    接收用户问题和会话ID，返回融合后的回答 + 溯源信息
    处理流程：Redis缓存检查 → 路由分类 → 对应链路处理 → 缓存结果 → 返回
    """
    start_time = time.time()
    question = request.query.strip()
    session_id = request.session_id.strip()

    logger.info(f"[{session_id[:8]}...] 收到问题：{question[:100]}")

    # ---- Step 1: 检查 Redis 缓存 ----
    if redis_cache and redis_cache.available:
        cached = redis_cache.get(question)
        if cached:
            cost_time = time.time() - start_time
            logger.info(f"[{session_id[:8]}...] 缓存命中，直接返回，耗时={cost_time:.3f}s")
            # 缓存命中也记录到对话历史
            memory_manager.add_user_question(session_id, question)
            memory_manager.add_assistant_answer(session_id, cached["answer"])
            return ChatResponse(
                answer=cached["answer"],
                source=cached.get("source", ""),
                cost_time=round(cost_time, 3),
            )

    # ---- Step 2: 加载历史对话上下文 ----
    conversation_history = memory_manager.format_history(session_id)

    # ---- Step 3: LLM 路由分类 ----
    route = question_router.classify(question)

    # ---- Step 4: 根据路由结果分流处理 ----
    if route == ROUTE_DOC:
        answer, source = await _handle_doc_route(question)
    elif route == ROUTE_SQL:
        answer, source = _handle_sql_route(question, conversation_history)
    elif route == ROUTE_MIX:
        answer, source = await _handle_mix_route(question, conversation_history)
    else:
        # 路由返回非预期值（包括 none），统一返回暂无相关信息
        logger.warning(f"[{session_id[:8]}...] 路由结果异常：'{route}'，返回默认回复")
        answer = "暂无相关信息，请更换问题重试"
        source = ""

    # ---- Step 5: 记录对话历史 ----
    memory_manager.add_user_question(session_id, question)
    memory_manager.add_assistant_answer(session_id, answer)

    # ---- Step 6: 写入 Redis 缓存 ----
    if redis_cache and redis_cache.available and answer:
        redis_cache.set(question, answer, source)

    # ---- Step 7: 返回结果 ----
    cost_time = time.time() - start_time
    logger.info(f"[{session_id[:8]}...] 请求完成，路由={route}，耗时={cost_time:.3f}s")

    return ChatResponse(
        answer=answer,
        source=source,
        cost_time=round(cost_time, 3),
    )


@app.post("/api/reset")
async def reset_session(request: ResetRequest):
    """
    会话重置接口
    清空指定会话的对话上下文记忆
    """
    session_id = request.session_id.strip()
    memory_manager.reset(session_id)
    logger.info(f"会话 {session_id[:8]}... 已重置")
    return {"message": "会话已重置", "session_id": session_id}


@app.post("/api/reindex", response_model=ReindexResponse)
async def reindex_documents():
    """
    文档重新索引接口
    重新加载 ./docs/ 目录下所有文档，重建 Milvus 向量库
    """
    logger.info("收到重新索引请求")
    success = doc_loader.index_all_documents()
    if success:
        return ReindexResponse(success=True, message="文档索引完成，Milvus 向量库已更新")
    else:
        return ReindexResponse(success=False, message="文档索引失败，请检查日志和文档目录")


# ==================== 三大链路处理函数 ====================

async def _handle_doc_route(question: str) -> tuple:
    """
    链路1：纯文档 RAG 处理
    - 向量检索 Milvus → 相似度检查 → 拼接 Prompt → LLM 生成回答 → 标注文档溯源
    入参：question (str) —— 用户问题
    出参：tuple —— (answer, source)
    """
    # Step 1: 向量检索（含相似度分数）
    docs, doc_source, best_score = doc_loader.search_documents(question)

    # Step 1.5: 相似度阈值检查 —— 最佳匹配分数过高说明问题与文档无关
    if not docs or best_score > SIMILARITY_THRESHOLD:
        logger.info(f"文档检索无相关结果（best_score={best_score:.4f} > threshold={SIMILARITY_THRESHOLD}），返回兜底回复")
        return "暂无相关信息，请更换问题重试", ""

    # Step 2: 拼接文档内容作为上下文
    context = "\n\n---\n\n".join(
        f"[{doc.metadata.get('source', '未知')}]\n{doc.page_content}"
        for doc in docs
    )

    # Step 3: 使用固定 RAG Prompt 生成回答
    rag_chain = RAG_ANSWER_PROMPT | default_llm | StrOutputParser()
    answer = rag_chain.invoke({"context": context, "question": question})
    answer = answer.strip()

    # Step 4: 构建溯源信息
    source = f"【来源】：{doc_source}"

    return answer, source


def _handle_sql_route(question: str, conversation_history: str) -> tuple:
    """
    链路2：纯数据 SQL 查询处理
    - NL2SQL → MySQL 执行 → 格式化 → 标注表溯源
    入参：question / conversation_history
    出参：tuple —— (answer, source)
    """
    answer, source = sql_processor.run(question, conversation_history)
    return answer, source


async def _handle_mix_route(question: str, conversation_history: str) -> tuple:
    """
    链路3：异构混合处理
    - 并行 SQL查询 + 向量检索 → LLM 融合 → 双向溯源
    入参：question / conversation_history
    出参：tuple —— (answer, source)
    """
    answer, source = await mix_processor.run(question, conversation_history)
    return answer, source


# ==================== 应用入口 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main_fastapi:app",
        host=FASTAPI_HOST,
        port=FASTAPI_PORT,
        reload=False,
        log_level="info",
    )
