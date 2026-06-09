# ============================================================
# main_streamlit.py —— Streamlit 前端页面入口
# 用途：提供轻量化聊天页面，展示功能
#   - 页面标题：设备售后异构数据智能问答系统
#   - 聊天布局：上下对话气泡，区分用户和机器人
#   - 功能按钮：【重置对话】（调用 /api/reset 接口）
#   - 交互逻辑：输入问题 → 点击发送 → 展示回答+溯源
# ============================================================

import uuid
import requests
import streamlit as st

# ==================== 页面配置 ====================
st.set_page_config(
    page_title="设备售后异构数据智能问答系统",
    page_icon="🔧",
    layout="centered",
)

# ==================== 后端 API 地址 ====================
API_BASE_URL = "http://localhost:8000"
CHAT_API = f"{API_BASE_URL}/api/chat"
RESET_API = f"{API_BASE_URL}/api/reset"

# ==================== 会话状态初始化 ====================
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "messages" not in st.session_state:
    st.session_state.messages = []


# ==================== 页面标题 ====================
st.title("🔧 设备售后异构数据智能问答系统")
st.caption("基于 LangChain 的 MySQL + 文档异构融合 RAG 售后智能问答")

# 侧边栏：操作区域
with st.sidebar:
    st.subheader("⚙️ 操作区")
    st.markdown(f"**会话ID**：`{st.session_state.session_id[:12]}...`")

    # 【重置对话】按钮
    if st.button("🔄 重置对话", use_container_width=True):
        try:
            resp = requests.post(RESET_API, json={
                "session_id": st.session_state.session_id
            })
            if resp.status_code == 200:
                st.session_state.messages = []
                st.session_state.session_id = str(uuid.uuid4())
                st.success("对话已重置，新会话ID已生成")
                st.rerun()
            else:
                st.error("重置失败，请检查后端服务是否正常运行")
        except requests.exceptions.ConnectionError:
            st.error("无法连接后端服务，请确认 FastAPI 已启动（端口8000）")

    st.divider()

    # 功能介绍
    st.subheader("📋 功能说明")
    st.markdown("""
    - **纯文档问答**：设备故障、维修方案查询
    - **纯数据查询**：客户、订单、工单、库存统计
    - **混合问答**：联合数据库 + 文档综合回答
    """)

    st.divider()

    # 示例问题
    st.subheader("💡 示例问题")
    st.markdown("**文档类：**")
    st.caption("B-200工业水泵 E01 故障怎么维修？")
    st.markdown("**数据类：**")
    st.caption("客户编号 C1008 购买了多少台设备？")
    st.markdown("**混合类：**")
    st.caption("工单WO20260301是什么故障？需要更换哪个备件，库存数量是多少？")

# ==================== 聊天消息展示区域 ====================
# 渲染历史消息
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ==================== 用户输入区域 ====================
user_input = st.chat_input("请输入您的问题...")

if user_input:
    user_question = user_input.strip()

    if not user_question:
        st.warning("请输入有效问题")
    else:
        # 1. 显示用户消息
        st.session_state.messages.append({"role": "user", "content": user_question})
        with st.chat_message("user"):
            st.markdown(user_question)

        # 2. 调用后端 API
        with st.chat_message("assistant"):
            with st.spinner("思考中..."):
                try:
                    resp = requests.post(
                        CHAT_API,
                        json={
                            "query": user_question,
                            "session_id": st.session_state.session_id,
                        },
                        timeout=120,  # 混合链路可能较慢
                    )

                    if resp.status_code == 200:
                        data = resp.json()
                        answer = data.get("answer", "抱歉，未获取到回答")
                        source = data.get("source", "")
                        cost_time = data.get("cost_time", 0)

                        # 拼接展示内容：回答 + 溯源 + 耗时
                        display_text = answer
                        if source:
                            display_text += f"\n\n📎 {source}"
                        if cost_time > 0:
                            display_text += f"\n\n⏱️ 耗时：{cost_time:.2f}秒"

                        st.markdown(display_text)
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": display_text,
                        })

                    else:
                        error_msg = f"❌ 服务返回错误（{resp.status_code}），请稍后重试"
                        st.error(error_msg)
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": error_msg,
                        })

                except requests.exceptions.ConnectionError:
                    error_msg = "❌ 无法连接后端服务，请确认 FastAPI 已启动（端口8000）"
                    st.error(error_msg)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": error_msg,
                    })

                except requests.exceptions.Timeout:
                    error_msg = "❌ 请求超时，请稍后重试"
                    st.error(error_msg)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": error_msg,
                    })
