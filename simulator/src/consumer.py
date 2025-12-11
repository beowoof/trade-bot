"""FastAPI consumer service with WebSocket endpoints that forward Redis pub/sub data"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import asyncio
import json
from typing import Dict, Set
from concurrent.futures import ThreadPoolExecutor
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
        self.executor = ThreadPoolExecutor(max_workers=10)

    async def connect(self, websocket: WebSocket, portfolio_id: str):
        """
        Accept WebSocket connection and setup Redis subscription

        Args:
            websocket: WebSocket connection
            portfolio_id: Portfolio/desk ID
        """
        await websocket.accept()

        # Subscribe to both portfolio data and advice channels
        portfolio_channel = RedisService.get_channel_name(portfolio_id)
        advice_channel = f"advice.{portfolio_id}"

        print(f"Setting up WebSocket for portfolio '{portfolio_id}'")
        print(f"  - Portfolio channel: {portfolio_channel}")
        print(f"  - Advice channel: {advice_channel}")

        # Initialize connection sets for both channels if needed
        for channel in [portfolio_channel, advice_channel]:
            if channel not in self.active_connections:
                self.active_connections[channel] = set()
                print(f"  - Created connection set for '{channel}'")

            # Add connection
            self.active_connections[channel].add(websocket)
            print(f"  - Added websocket to '{channel}' (total: {len(self.active_connections[channel])})")

            # Start Redis listener if not already running for this channel
            if channel not in self.redis_listeners:
                print(f"  - Starting Redis listener for '{channel}'...")
                self.redis_listeners[channel] = asyncio.create_task(
                    self._listen_redis(channel)
                )
                print(f"  ✓ Started Redis listener for channel '{channel}'")
            else:
                print(f"  - Redis listener already running for '{channel}'")

        print(f"✓ WebSocket connected for {portfolio_id}")

    def disconnect(self, websocket: WebSocket, portfolio_id: str):
        """
        Remove WebSocket connection and cleanup if needed

        Args:
            websocket: WebSocket connection
            portfolio_id: Portfolio/desk ID
        """
        portfolio_channel = RedisService.get_channel_name(portfolio_id)
        advice_channel = f"advice.{portfolio_id}"

        for channel in [portfolio_channel, advice_channel]:
            if channel in self.active_connections:
                self.active_connections[channel].discard(websocket)

                # If no more connections for this channel, stop Redis listener
                if not self.active_connections[channel]:
                    if channel in self.redis_listeners:
                        self.redis_listeners[channel].cancel()
                        del self.redis_listeners[channel]
                        print(f"Stopped Redis listener for channel '{channel}'")

                    del self.active_connections[channel]

        print(f"WebSocket disconnected for {portfolio_id}")

    async def _listen_redis(self, channel: str):
        """
        Listen to Redis pub/sub channel and broadcast to WebSocket clients

        Args:
            channel: Redis channel name
        """
        print(f"[_listen_redis] Task started for channel '{channel}'")

        # Run blocking Redis operations in executor
        loop = asyncio.get_event_loop()

        def redis_listener():
            """Blocking Redis listener that runs in a thread"""
            print(f"[Thread] Starting Redis listener for '{channel}'...")
            redis_service = RedisService()
            redis_service.connect()
            pubsub = redis_service.subscribe(channel)
            print(f"[Thread] Listening to Redis channel '{channel}'...")

            try:
                for message in pubsub.listen():
                    if message["type"] == "message":
                        # Schedule the async message handling in the event loop
                        asyncio.run_coroutine_threadsafe(
                            self._handle_redis_message(channel, message["data"]),
                            loop
                        )
            except Exception as e:
                print(f"[Thread] Error in Redis listener for '{channel}': {e}")
            finally:
                redis_service.close()
                print(f"[Thread] Closed Redis listener for '{channel}'")

        # Run the blocking listener in a thread
        try:
            await loop.run_in_executor(self.executor, redis_listener)
        except asyncio.CancelledError:
            print(f"Redis listener cancelled for channel '{channel}'")

    async def _handle_redis_message(self, channel: str, data: str):
        """Handle a Redis message asynchronously"""
        print(f"Received message on channel '{channel}' (type: {type(data)})")

        # Parse JSON string to object for WebSocket JSON serialization
        try:
            if isinstance(data, str):
                data_obj = json.loads(data)
            else:
                data_obj = data
        except json.JSONDecodeError:
            print(f"Failed to parse JSON from channel '{channel}': {data}")
            return

        # Broadcast to all connected WebSocket clients
        if channel in self.active_connections:
            disconnected = set()
            success_count = 0

            for websocket in self.active_connections[channel]:
                try:
                    # Send as JSON object (Angular WebSocket will receive parsed object)
                    await websocket.send_json(data_obj)
                    success_count += 1
                except Exception as e:
                    print(f"Error sending to WebSocket on channel '{channel}': {type(e).__name__}: {e}")
                    print(f"Data type: {type(data_obj)}, Keys: {data_obj.keys() if isinstance(data_obj, dict) else 'N/A'}")
                    disconnected.add(websocket)

            # Remove disconnected clients
            for ws in disconnected:
                self.active_connections[channel].discard(ws)

            if success_count > 0:
                print(f"Successfully sent message on channel '{channel}' to {success_count} client(s)")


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
