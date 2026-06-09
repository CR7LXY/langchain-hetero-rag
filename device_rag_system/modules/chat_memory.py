# ============================================================
# chat_memory.py —— 多轮对话记忆管理
# 用途：为每个前端会话独立维护对话历史，支持多轮连续追问
#   - 基于会话ID隔离不同用户的对话上下文
#   - 自动记录每轮问答（用户问题 + 系统回答）
#   - 支持重置指定会话的历史记录
#   - 将历史格式化为字符串，供下游链路注入 Prompt
# ============================================================

import logging
from typing import List, Dict, Tuple

logger = logging.getLogger(__name__)


class ChatMemoryManager:
    """
    对话记忆管理器
    以字典维护多个会话的对话历史，每个 session_id 对应一条独立的对话记录
    """

    def __init__(self, max_history_turns: int = 10):
        """
        初始化记忆管理器
        入参：max_history_turns (int) —— 每个会话最多保留的对话轮数，默认10轮
        """
        # 数据结构：{ session_id: [ {"role": "user"/"assistant", "content": "..."}, ... ] }
        self._store: Dict[str, List[Dict[str, str]]] = {}
        self.max_history_turns = max_history_turns

    def get_history(self, session_id: str) -> List[Dict[str, str]]:
        """
        获取指定会话的完整对话历史
        入参：session_id (str) —— 会话唯一标识
        出参：List[Dict] —— 对话消息列表
        """
        return self._store.get(session_id, [])

    def add_message(self, session_id: str, role: str, content: str):
        """
        向指定会话添加一条消息
        入参：
            session_id (str) —— 会话唯一标识
            role      (str) —— 消息角色，"user" 或 "assistant"
            content   (str) —— 消息内容
        """
        if session_id not in self._store:
            self._store[session_id] = []

        self._store[session_id].append({
            "role": role,
            "content": content,
        })

        # 超过最大轮数时，移除最早的消息（保留最近 N 轮）
        # 一轮 = 一次用户提问 + 一次助手回答 = 2条消息
        max_messages = self.max_history_turns * 2
        if len(self._store[session_id]) > max_messages:
            self._store[session_id] = self._store[session_id][-max_messages:]

        logger.debug(f"会话 {session_id[:8]}... 添加消息：role={role}, 当前消息数={len(self._store[session_id])}")

    def add_user_question(self, session_id: str, question: str):
        """记录用户问题（便捷方法）"""
        self.add_message(session_id, "user", question)

    def add_assistant_answer(self, session_id: str, answer: str):
        """记录系统回答（便捷方法）"""
        self.add_message(session_id, "assistant", answer)

    def format_history(self, session_id: str) -> str:
        """
        将对话历史格式化为可嵌入 Prompt 的文本字符串
        入参：session_id (str) —— 会话唯一标识
        出参：str —— 格式化后的对话历史文本，无历史时返回空字符串
        """
        history = self.get_history(session_id)
        if not history:
            return ""

        lines = ["【历史对话记录】"]
        for i, msg in enumerate(history, 1):
            role_label = "用户" if msg["role"] == "user" else "助手"
            lines.append(f"{i}. {role_label}：{msg['content']}")

        return "\n".join(lines)

    def reset(self, session_id: str):
        """
        重置（清空）指定会话的对话历史
        入参：session_id (str) —— 会话唯一标识
        """
        if session_id in self._store:
            del self._store[session_id]
            logger.info(f"会话 {session_id[:8]}... 已重置")
        else:
            logger.info(f"会话 {session_id[:8]}... 不存在，无需重置")

    def get_last_n_messages(self, session_id: str, n: int = 4) -> str:
        """
        获取最近 N 条消息的简要文本（用于让 LLM 理解当前对话上下文）
        入参：
            session_id (str) —— 会话唯一标识
            n         (int) —— 获取最近 N 条消息
        出参：str —— 简化的对话上下文文本
        """
        history = self.get_history(session_id)
        if not history:
            return ""

        recent = history[-n:]
        lines = []
        for msg in recent:
            role_label = "用户" if msg["role"] == "user" else "助手"
            # 截断过长内容
            content = msg["content"][:200] + "..." if len(msg["content"]) > 200 else msg["content"]
            lines.append(f"{role_label}：{content}")

        return "\n".join(lines)
