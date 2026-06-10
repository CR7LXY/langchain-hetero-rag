# ============================================================
# doc_loader.py —— 文档加载、切片、向量化、Milvus 检索
# 用途：处理非结构化文档的全生命周期管理
#   - 加载 ./docs/ 目录下的 txt/pdf/docx 文件
#   - RecursiveCharacterTextSplitter 切片 (800/100)
#   - 向量化存入 Milvus 集合 device_doc_collection
#   - 提供向量检索接口（Top-K=4）
# ============================================================

import os
import logging
from typing import List, Optional, Tuple

from langchain_community.document_loaders import TextLoader, PyPDFLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Milvus
from langchain_core.documents import Document

from config import (
    MILVUS_HOST,
    MILVUS_PORT,
    MILVUS_COLLECTION_NAME,
    DOCS_DIR,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    RETRIEVAL_TOP_K,
    SIMILARITY_THRESHOLD,
    SUPPORTED_DOC_EXTENSIONS,
    EMBEDDING_MODEL_NAME,
    EMBEDDING_DEVICE,
)

logger = logging.getLogger(__name__)


class DocLoader:
    """
    文档加载与向量检索处理器
    负责文档加载、文本切片、向量嵌入、Milvus 存取、相似度检索
    """

    def __init__(self):
        """初始化嵌入模型和文本分割器"""
        # 初始化 HuggingFace 嵌入模型（本地运行，无需外部 API）
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_NAME,
            model_kwargs={"device": EMBEDDING_DEVICE},
            encode_kwargs={"normalize_embeddings": True},
        )

        # 初始化文本分割器
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
        )

        # Milvus 连接参数
        self.connection_args = {
            "host": MILVUS_HOST,
            "port": MILVUS_PORT,
        }

        # 向量存储实例（延迟初始化）
        self.vector_store: Optional[Milvus] = None

    def _get_loader(self, file_path: str):
        """
        根据文件扩展名返回对应的文档加载器
        入参：file_path (str) —— 文件绝对路径
        出参：LangChain DocumentLoader 实例
        """
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".txt":
            return TextLoader(file_path, encoding="utf-8")
        elif ext == ".pdf":
            return PyPDFLoader(file_path)
        elif ext == ".docx":
            return Docx2txtLoader(file_path)
        else:
            raise ValueError(f"不支持的文件格式：{ext}，仅支持 {SUPPORTED_DOC_EXTENSIONS}")

    def load_documents(self, docs_dir: str = DOCS_DIR) -> List[Document]:
        """
        加载指定目录下所有支持的文档文件
        入参：docs_dir (str) —— 文档目录路径
        出参：List[Document] —— 加载后的文档对象列表
        """
        all_documents = []

        if not os.path.exists(docs_dir):
            logger.warning(f"文档目录不存在：{docs_dir}，将创建该目录")
            os.makedirs(docs_dir, exist_ok=True)
            return all_documents

        for filename in os.listdir(docs_dir):
            file_path = os.path.join(docs_dir, filename)

            # 跳过非文件、隐藏文件
            if not os.path.isfile(file_path) or filename.startswith("."):
                continue

            # 检查文件扩展名
            ext = os.path.splitext(filename)[1].lower()
            if ext not in SUPPORTED_DOC_EXTENSIONS:
                logger.info(f"跳过不支持的文件格式：{filename}")
                continue

            try:
                logger.info(f"正在加载文档：{filename}")
                loader = self._get_loader(file_path)
                docs = loader.load()

                # 为每个文档片段添加来源文件名元数据
                for doc in docs:
                    doc.metadata["source"] = filename

                all_documents.extend(docs)
                logger.info(f"文档 {filename} 加载成功，共 {len(docs)} 个片段（切片前）")

            except Exception as e:
                logger.error(f"加载文档 {filename} 失败：{e}", exc_info=True)
                continue

        logger.info(f"所有文档加载完成，共 {len(all_documents)} 个原始片段")
        return all_documents

    def split_documents(self, documents: List[Document]) -> List[Document]:
        """
        使用 RecursiveCharacterTextSplitter 对文档进行切片
        入参：documents (List[Document]) —— 待切片的文档列表
        出参：List[Document] —— 切片后的文档片段列表
        """
        if not documents:
            logger.warning("没有文档需要切片")
            return []

        chunks = self.text_splitter.split_documents(documents)
        logger.info(f"文档切片完成：{len(documents)} 个原始片段 → {len(chunks)} 个切片")
        return chunks

    def create_or_update_vector_store(
        self, documents: List[Document], drop_old: bool = True
    ) -> Milvus:
        """
        创建或更新 Milvus 向量库
        入参：
            documents (List[Document]) —— 切片后的文档列表
            drop_old  (bool) —— 是否删除旧集合后重建
        出参：Milvus 向量存储实例
        """
        if not documents:
            logger.warning("文档列表为空，跳过向量库创建")
            return None

        # 如果要求删除旧集合，先尝试删除
        if drop_old:
            try:
                from pymilvus import connections, utility

                connections.connect(
                    alias="default",
                    host=MILVUS_HOST,
                    port=MILVUS_PORT,
                )
                if utility.has_collection(MILVUS_COLLECTION_NAME):
                    utility.drop_collection(MILVUS_COLLECTION_NAME)
                    logger.info(f"已删除旧集合：{MILVUS_COLLECTION_NAME}")
                connections.disconnect("default")
            except Exception as e:
                logger.warning(f"删除旧集合时出现异常（可能不存在）：{e}")

        # 从文档创建向量库
        logger.info(f"正在创建向量库，文档数：{len(documents)}")
        self.vector_store = Milvus.from_documents(
            documents=documents,
            embedding=self.embeddings,
            connection_args=self.connection_args,
            collection_name=MILVUS_COLLECTION_NAME,
            drop_old=False,  # 已在上面手动处理
        )
        logger.info(f"向量库创建成功，集合名：{MILVUS_COLLECTION_NAME}")
        return self.vector_store

    def connect_vector_store(self) -> Optional[Milvus]:
        """
        连接到已有的 Milvus 向量库（不重建）
        出参：Milvus 向量存储实例，连接失败返回 None
        """
        try:
            self.vector_store = Milvus(
                embedding_function=self.embeddings,
                connection_args=self.connection_args,
                collection_name=MILVUS_COLLECTION_NAME,
            )
            logger.info(f"已连接到 Milvus 集合：{MILVUS_COLLECTION_NAME}")
            return self.vector_store
        except Exception as e:
            logger.error(f"连接 Milvus 失败：{e}")
            return None

    def search_documents(self, query: str, top_k: int = RETRIEVAL_TOP_K) -> Tuple[List[Document], str, float]:
        """
        向量相似度检索
        入参：
            query  (str) —— 用户查询文本
            top_k  (int) —— 返回的文档片段数量，默认4
        出参：
            Tuple[List[Document], str, float] —— (相关文档片段列表, 去重后的来源文件名, 最佳匹配L2距离)
        """
        if self.vector_store is None:
            connected = self.connect_vector_store()
            if connected is None:
                logger.error("Milvus 未连接，无法检索")
                return [], "", float("inf")

        try:
            docs_with_scores = self.vector_store.similarity_search_with_score(
                query, k=top_k
            )
            docs = [doc for doc, _ in docs_with_scores]
            best_score = docs_with_scores[0][1] if docs_with_scores else float("inf")

            # 提取来源文件名（去重）
            sources = list(set(
                doc.metadata.get("source", "未知文档") for doc in docs
            ))
            source_str = "、".join(sources) if sources else "未知来源"

            logger.info(f"文档检索完成：查询='{query[:50]}...'，召回 {len(docs)} 条，最佳分数={best_score:.4f}，来源={source_str}")
            return docs, source_str, best_score

        except Exception as e:
            logger.error(f"文档检索失败：{e}", exc_info=True)
            return [], "", float("inf")

    def index_all_documents(self) -> bool:
        """
        一键执行：加载文档 → 切片 → 向量化 → 存入 Milvus
        出参：bool —— True=成功，False=失败
        """
        try:
            documents = self.load_documents()
            if not documents:
                logger.warning("未找到任何可处理的文档")
                return False

            chunks = self.split_documents(documents)
            if not chunks:
                logger.warning("文档切片结果为空")
                return False

            self.create_or_update_vector_store(chunks, drop_old=True)
            logger.info("文档索引全流程完成")
            return True

        except Exception as e:
            logger.error(f"文档索引失败：{e}", exc_info=True)
            return False
