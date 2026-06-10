# 🔧 设备售后异构数据智能问答系统

基于 LangChain 的 MySQL + 文档异构融合 RAG 售后智能问答系统。

## 📁 项目目录结构

```
device_rag_system/
├── config.py               # 所有配置：数据库、向量库、Redis、模型配置
├── requirements.txt        # 项目依赖清单
├── docker-compose.yml      # Docker 基础设施编排（MySQL + Redis + Milvus）
├── init_db.sql             # MySQL 建表 + 测试数据初始化脚本
├── main_fastapi.py         # FastAPI 后端服务入口
├── main_streamlit.py       # Streamlit 前端页面入口
├── README.md               # 部署&启动说明
├── docs/                   # 测试文档目录
│   ├── B-200工业水泵_故障维修手册.txt
│   └── A-100空压机_使用与故障说明.txt
├── modules/                # 业务模块分层
│   ├── __init__.py
│   ├── doc_loader.py       # 文档加载、切片、向量化、Milvus 操作
│   ├── sql_chain.py        # 数据库查询、SQL生成与执行
│   ├── router.py           # 问题路由分类模块
│   ├── chat_memory.py      # 多轮对话记忆管理
│   ├── cache_redis.py      # Redis 缓存工具
│   └── mix_chain.py        # 异构数据融合逻辑
└── utils/                  # 通用工具函数
    ├── __init__.py
    └── common.py           # SQL校验、格式化、异常处理
```

---

## 🚀 部署 & 启动步骤

### 前置环境要求

| 软件 | 版本要求 | 说明 |
|------|----------|------|
| Python | 3.10 ~ 3.12 | 推荐 3.11 |
| Docker Desktop | 最新版 | 用于运行 MySQL + Redis + Milvus |
| pip | 最新版 | `python -m pip install --upgrade pip` |

### Step 1：克隆/进入项目目录

```bash
cd device_rag_system
```

### Step 2：安装 Python 依赖

```bash
pip install -r requirements.txt
```

> **注意**：首次运行时会自动下载 Embedding 模型 `BAAI/bge-small-zh-v1.5`（约 100MB），请保持网络畅通。

### Step 3：启动 Docker 基础设施服务

```bash
docker compose up -d
```

这将启动以下服务：

| 服务 | 端口 | 说明 |
|------|------|------|
| MySQL 8.0 | 3306 | 结构化业务数据（自动建表+导入测试数据） |
| Redis 7 | 6379 | 问答结果缓存 |
| Milvus 2.4 | 19530 | 向量数据库 |
| etcd | 2379 | Milvus 元数据存储（内部） |
| MinIO | 9000/9001 | Milvus 对象存储（内部） |

**等待所有服务就绪：**

```bash
# 检查服务状态（所有服务显示 healthy 或 running 即可）
docker compose ps
```

MySQL 会在首次启动时自动执行 `init_db.sql` 脚本，创建 4 张业务表并插入测试数据。

**验证 MySQL：**

```bash
docker exec -it device_rag_mysql mysql -uroot -pdevice_rag_2024 device_after_sale_db -e "SHOW TABLES;"
# 应显示：customer, product_order, service_workorder, spare_parts
```

**验证 Milvus：**

```bash
docker exec -it device_rag_milvus curl -s http://localhost:9091/healthz
# 应返回 OK
```

### Step 4：文档索引（重要）

首次运行前需要将文档向量化存入 Milvus：

```bash
# 方式1：通过 API 接口索引（推荐）
# 先启动后端，再调用索引接口
python main_fastapi.py &
curl -X POST http://localhost:8001/api/reindex
```

或使用 Python 脚本执行索引：

```bash
python -c "
from modules.doc_loader import DocLoader
loader = DocLoader()
success = loader.index_all_documents()
print('索引完成' if success else '索引失败')
"
```

### Step 5：启动 FastAPI 后端

```bash
python main_fastapi.py
```

后端启动在 `http://localhost:8001`，API 文档地址：`http://localhost:8001/docs`

### Step 6：启动 Streamlit 前端（新终端窗口）

```bash
streamlit run main_streamlit.py
```

前端启动在 `http://localhost:8501`，浏览器自动打开。

---

## 📡 API 接口文档

### POST /api/chat —— 智能问答

```json
// 请求体
{
  "query": "B-200工业水泵 E01 故障怎么维修？",
  "session_id": "test-session-001"
}

// 响应体
{
  "answer": "根据维修手册，E01故障表现为设备开机报错无法启动。排查步骤：1) 检查电源线路是否松动；2) 检测启动继电器是否损坏；3) 更换对应备件P001启动继电器。",
  "source": "【来源】：B-200工业水泵_故障维修手册.txt",
  "cost_time": 2.351
}
```

### POST /api/reset —— 重置会话

```json
// 请求体
{"session_id": "test-session-001"}

// 响应体
{"message": "会话已重置", "session_id": "test-session-001"}
```

### POST /api/reindex —— 重新索引文档

```json
// 响应体
{"success": true, "message": "文档索引完成，Milvus 向量库已更新"}
```

---

## ✅ 测试用例 & 预期效果

### 纯文档测试

| # | 问题 | 预期路由 | 预期来源 |
|---|------|----------|----------|
| 1 | B-200工业水泵 E01 故障怎么维修？ | doc | B-200工业水泵_故障维修手册.txt |
| 2 | A-100空压机 E03 故障原因是什么？ | doc | A-100空压机_使用与故障说明.txt |

### 纯数据测试

| # | 问题 | 预期路由 | 预期来源 |
|---|------|----------|----------|
| 1 | 客户编号 C1008 购买了多少台设备？ | sql | customer, product_order |
| 2 | 备件 P001 库存有多少？ | sql | spare_parts |
| 3 | 客户C1008有几条售后工单？ | sql | customer, service_workorder |

### 异构混合测试（核心验收）

| # | 问题 | 预期路由 | 预期来源 |
|---|------|----------|----------|
| 1 | 客户C1008的所有工单对应的故障代码和维修方案分别是什么？ | mix | 表 + 文档 |
| 2 | 工单WO20260301是什么故障？需要更换哪个备件，库存数量是多少？ | mix | 表 + 文档 |

### 多轮对话测试

| 轮次 | 问题 | 说明 |
|------|------|------|
| 第1轮 | 客户C1008有哪些报修记录？ | 应返回2条工单记录 |
| 第2轮 | 里面E01故障需要更换什么备件，库存多少？ | 应结合上文回答：备件P001，库存25 |

### 异常测试

| # | 问题 | 预期回答 |
|---|------|----------|
| 1 | 今天天气怎么样 | 暂无相关信息，请更换问题重试 |

---

## ⚙️ 配置说明

所有配置集中在 `config.py`，支持环境变量覆盖：

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `LLM_API_KEY` | DeepSeek Key | 大模型 API Key |
| `LLM_BASE_URL` | https://api.deepseek.com/v1 | 模型 API 地址 |
| `LLM_MODEL` | deepseek-chat | 模型名称 |
| `MYSQL_HOST` | localhost | MySQL 地址 |
| `MYSQL_PASSWORD` | device_rag_2024 | MySQL 密码 |
| `MILVUS_HOST` | localhost | Milvus 地址 |
| `REDIS_HOST` | localhost | Redis 地址 |

> 切换模型：修改 `LLM_BASE_URL`、`LLM_MODEL`、`LLM_API_KEY` 即可适配任何兼容 OpenAI 接口的模型。

---

## 🛑 停止服务

```bash
# 停止 Docker 服务
docker compose down

# 如需同时清除数据卷
docker compose down -v
```
