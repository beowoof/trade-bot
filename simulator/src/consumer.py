"""FastAPI consumer service with WebSocket endpoints that forward Redis pub/sub data"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import asyncio
from typing import Dict, Set
from .redis_service import RedisService


app = FastAPI()

# Track active WebSocket connections per channel
active_connections: Dict[str, Set[WebSocket]] = {}


class ConnectionManager:
    """Manages WebSocket connections and Redis subscriptions"""

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self.redis_listeners: Dict[str, asyncio.Task] = {}
        self.redis_service = RedisService()

    async def connect(self, websocket: WebSocket, portfolio_id: str):
        """
        Accept WebSocket connection and setup Redis subscription

        Args:
            websocket: WebSocket connection
            portfolio_id: Portfolio/desk ID
        """
        await websocket.accept()

        channel = RedisService.get_channel_name(portfolio_id)

        # Initialize connection set for this channel if needed
        if channel not in self.active_connections:
            self.active_connections[channel] = set()

        # Add connection
        self.active_connections[channel].add(websocket)

        # Start Redis listener if not already running for this channel
        if channel not in self.redis_listeners:
            self.redis_listeners[channel] = asyncio.create_task(
                self._listen_redis(channel)
            )
            print(f"Started Redis listener for channel '{channel}'")

        print(f"WebSocket connected for {portfolio_id} (channel: {channel}, total: {len(self.active_connections[channel])})")

    def disconnect(self, websocket: WebSocket, portfolio_id: str):
        """
        Remove WebSocket connection and cleanup if needed

        Args:
            websocket: WebSocket connection
            portfolio_id: Portfolio/desk ID
        """
        channel = RedisService.get_channel_name(portfolio_id)

        if channel in self.active_connections:
            self.active_connections[channel].discard(websocket)

            # If no more connections for this channel, stop Redis listener
            if not self.active_connections[channel]:
                if channel in self.redis_listeners:
                    self.redis_listeners[channel].cancel()
                    del self.redis_listeners[channel]
                    print(f"Stopped Redis listener for channel '{channel}'")

                del self.active_connections[channel]

        print(f"WebSocket disconnected for {portfolio_id} (channel: {channel})")

    async def _listen_redis(self, channel: str):
        """
        Listen to Redis pub/sub channel and broadcast to WebSocket clients

        Args:
            channel: Redis channel name
        """
        try:
            # Create a dedicated Redis connection for this subscription
            redis_service = RedisService()
            redis_service.connect()
            pubsub = redis_service.subscribe(channel)

            print(f"Listening to Redis channel '{channel}'...")

            # Listen for messages
            for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]

                    # Broadcast to all connected WebSocket clients
                    if channel in self.active_connections:
                        disconnected = set()

                        for websocket in self.active_connections[channel]:
                            try:
                                await websocket.send_text(data)
                            except Exception as e:
                                print(f"Error sending to WebSocket: {e}")
                                disconnected.add(websocket)

                        # Remove disconnected clients
                        for ws in disconnected:
                            self.active_connections[channel].discard(ws)

        except asyncio.CancelledError:
            print(f"Redis listener cancelled for channel '{channel}'")
        except Exception as e:
            print(f"Error in Redis listener for channel '{channel}': {e}")
        finally:
            redis_service.close()


# Global connection manager
manager = ConnectionManager()


@app.on_event("startup")
async def startup_event():
    """Initialize Redis connection on startup"""
    try:
        manager.redis_service.connect()
        print(f"Consumer connected to Redis at {manager.redis_service.host}:{manager.redis_service.port}")
    except Exception as e:
        print(f"Failed to connect to Redis: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    # Cancel all Redis listeners
    for task in manager.redis_listeners.values():
        task.cancel()

    # Close Redis connections
    manager.redis_service.close()
    print("Consumer service shut down")


@app.websocket("/ws/portfolio/{portfolio_id}")
async def websocket_endpoint(websocket: WebSocket, portfolio_id: str):
    """
    WebSocket endpoint that subscribes to Redis and forwards updates to UI

    Args:
        websocket: WebSocket connection
        portfolio_id: Portfolio/desk ID (e.g., 'DESK-001')
    """
    await manager.connect(websocket, portfolio_id)

    try:
        # Keep connection alive - actual data comes from Redis listener
        while True:
            # Listen for any client messages (ping/pong, etc.)
            await websocket.receive_text()

    except WebSocketDisconnect:
        manager.disconnect(websocket, portfolio_id)
    except Exception as e:
        print(f"WebSocket error for {portfolio_id}: {e}")
        manager.disconnect(websocket, portfolio_id)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {"status": "ok", "service": "portfolio-consumer"}


@app.get("/health")
async def health():
    """Health check endpoint"""
    channels = list(manager.active_connections.keys())
    total_connections = sum(len(conns) for conns in manager.active_connections.values())

    return {
        "status": "healthy",
        "active_channels": len(channels),
        "total_connections": total_connections,
        "channels": channels
    }
