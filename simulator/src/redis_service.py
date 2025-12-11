"""Redis pub/sub service for portfolio updates"""
import redis
import json
from typing import Optional
import os


class RedisService:
    """Manages Redis connection and pub/sub operations"""

    def __init__(self, host: str = None, port: int = None):
        """
        Initialize Redis connection

        Args:
            host: Redis host (defaults to env var REDIS_HOST or 'localhost')
            port: Redis port (defaults to env var REDIS_PORT or 6379)
        """
        self.host = host or os.getenv("REDIS_HOST", "localhost")
        self.port = port or int(os.getenv("REDIS_PORT", "6379"))
        self.client: Optional[redis.Redis] = None
        self.pubsub: Optional[redis.client.PubSub] = None

    def connect(self):
        """Establish Redis connection"""
        self.client = redis.Redis(
            host=self.host,
            port=self.port,
            decode_responses=True,
            socket_keepalive=True,
            socket_connect_timeout=5,
            health_check_interval=30
        )
        # Test connection
        self.client.ping()

    def publish(self, channel: str, message: str):
        """
        Publish message to Redis channel

        Args:
            channel: Channel name (e.g., 'portfolio.DESK-001')
            message: JSON string to publish
        """
        if not self.client:
            raise RuntimeError("Redis client not connected. Call connect() first.")
        self.client.publish(channel, message)

    def subscribe(self, channel: str):
        """
        Subscribe to Redis channel

        Args:
            channel: Channel name to subscribe to

        Returns:
            PubSub object for listening to messages
        """
        if not self.client:
            raise RuntimeError("Redis client not connected. Call connect() first.")

        self.pubsub = self.client.pubsub()
        self.pubsub.subscribe(channel)
        return self.pubsub

    def close(self):
        """Close Redis connections"""
        if self.pubsub:
            self.pubsub.close()
        if self.client:
            self.client.close()

    @staticmethod
    def get_channel_name(portfolio_id: str) -> str:
        """
        Generate Redis channel name for a portfolio

        Args:
            portfolio_id: Portfolio ID (e.g., 'DESK-001')

        Returns:
            Channel name (e.g., 'portfolio.DESK-001')
        """
        return f"portfolio.{portfolio_id}"
