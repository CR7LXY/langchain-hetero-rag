# ============================================================
# config.py —— 项目全局配置文件
# 用途：集中管理所有连接信息与业务参数
# 说明：所有硬编码配置统一抽离到此文件，禁止在其他文件中硬编码
# ============================================================

import os

# ==================== MySQL 数据库配置 ====================
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "device_rag_2024")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "device_after_sale_db")
MYSQL_CHARSET = "utf8mb4"

# SQLAlchemy 连接 URI 格式
MYSQL_URI = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset={MYSQL_CHARSET}"

# ==================== Milvus 向量数据库配置 ====================
MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = os.getenv("MILVUS_PORT", "19530")
MILVUS_COLLECTION_NAME = "device_doc_collection"  # 固定集合名，禁止修改

# ==================== Redis 缓存配置 ====================
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_CACHE_TTL = 600  # 缓存过期时间：10分钟（600秒）

# ==================== LLM 大模型配置（兼容 OpenAI 接口格式） ====================
# 当前使用 DeepSeek，如需切换为其他兼容 OpenAI 接口的模型，修改以下三项即可
LLM_API_KEY = os.getenv("LLM_API_KEY", "sk-6b14cbc4621e4a089bae2793487bfea8")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))

# 路由分类专用模型参数（使用较低温度以保证分类稳定性）
ROUTER_TEMPERATURE = float(os.getenv("ROUTER_TEMPERATURE", "0.0"))

# ==================== Embedding 嵌入模型配置 ====================
# DeepSeek 不提供 Embedding API，因此使用本地 sentence-transformers 模型
# 选用 bge-small-zh-v1.5：专为中文优化，体积小（~100MB），效果好
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-zh-v1.5")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")  # 如需 GPU 加速改为 cuda

# ==================== 文档处理参数 ====================
CHUNK_SIZE = 800        # 文本分片大小（字符数）
CHUNK_OVERLAP = 100     # 相邻分片重叠大小
RETRIEVAL_TOP_K = 4     # 向量检索默认返回 Top-K 文档片段
SIMILARITY_THRESHOLD = 1.0  # 相似度阈值：最佳匹配的L2距离低于此值才认为相关（BGE归一化L2: 0=最相似, 2=最不相似）

# 文档存放目录（相对于项目根目录）
DOCS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs")

# 支持解析的文档格式
SUPPORTED_DOC_EXTENSIONS = (".txt", ".pdf", ".docx")

# ==================== FastAPI 服务配置 ====================
FASTAPI_HOST = os.getenv("FASTAPI_HOST", "0.0.0.0")
FASTAPI_PORT = int(os.getenv("FASTAPI_PORT", "8001"))

# ==================== Streamlit 前端配置 ====================
STREAMLIT_PORT = int(os.getenv("STREAMLIT_PORT", "8501"))

# ==================== 常量定义 ====================
# 路由分类结果枚举
ROUTE_DOC = "doc"    # 纯文档类问题
ROUTE_SQL = "sql"    # 纯数据类问题
ROUTE_MIX = "mix"    # 异构混合问题

VALID_ROUTES = {ROUTE_DOC, ROUTE_SQL, ROUTE_MIX}
