# ============================================================
# cache_redis.py —— Redis 缓存工具
# 用途：缓存高频问答结果，减少重复计算
#   - 缓存键：MD5(用户问题)
#   - 缓存值：完整回答 + 溯源信息（JSON格式）
#   - 过期时间：10分钟（600秒）
#   - 查询逻辑：先查缓存，命中直接返回；未命中走完整链路
# ============================================================

import json
import logging
from typing import Optional, Dict

import redis

from config import REDIS_HOST, REDIS_PORT, REDIS_DB, REDIS_CACHE_TTL
from utils.common import generate_cache_key

logger = logging.getLogger(__name__)


class RedisCache:
    """
    Redis 缓存管理器
    封装缓存的读写操作，支持连接异常降级（Redis不可用时自动跳过缓存）
    """

    def __init__(self):
        """初始化 Redis 连接"""
        self._client: Optional[redis.Redis] = None
        self._available = False
        self._init_client()

    def _init_client(self):
        """尝试建立 Redis 连接"""
        try:
            self._client = redis.Redis(
                host=REDIS_HOST,
                port=REDIS_PORT,
                db=REDIS_DB,
                decode_responses=True,  # 自动将 bytes 解码为 str
                socket_connect_timeout=3,
                socket_timeout=3,
            )
            # 测试连接
            self._client.ping()
            self._available = True
            logger.info(f"Redis 连接成功：{REDIS_HOST}:{REDIS_PORT}")
        except Exception as e:
            self._available = False
            logger.warning(f"Redis 连接失败，将跳过缓存功能：{e}")

    @property
    def available(self) -> bool:
        """检查 Redis 是否可用"""
        return self._available

    def get(self, question: str) -> Optional[Dict[str, str]]:
        """
        查询缓存
        入参：question (str) —— 用户原始问题
        出参：Optional[Dict] —— 缓存命中时返回 {"answer": "...", "source": "..."}，未命中返回 None
        """
        if not self._available or self._client is None:
            return None

        try:
            cache_key = generate_cache_key(question)
            cached = self._client.get(cache_key)

            if cached:
                data = json.loads(cached)
                logger.info(f"Redis 缓存命中：key={cache_key[:16]}...")
                return data
            else:
                logger.info(f"Redis 缓存未命中：key={cache_key[:16]}...")
                return None

        except Exception as e:
            logger.error(f"Redis 读取异常：{e}")
            return None

    def set(self, question: str, answer: str, source: str):
        """
        写入缓存
        入参：
            question (str) —— 用户原始问题
            answer   (str) —— 系统回答内容
            source   (str) —— 溯源信息
        """
        if not self._available or self._client is None:
            return

        try:
            cache_key = generate_cache_key(question)
            value = json.dumps({
                "answer": answer,
                "source": source,
            }, ensure_ascii=False)

            self._client.setex(
                name=cache_key,
                time=REDIS_CACHE_TTL,
                value=value,
            )
            logger.info(f"Redis 缓存写入成功：key={cache_key[:16]}..., ttl={REDIS_CACHE_TTL}s")

        except Exception as e:
            logger.error(f"Redis 写入异常：{e}")
