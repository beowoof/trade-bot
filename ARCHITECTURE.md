# Trade Bot Architecture - BFF Pattern with Redis Streaming

## Overview

This project implements a Backend-for-Frontend (BFF) pattern using Redis pub/sub to decouple the simulation engine from WebSocket connections. This architecture ensures that simulations continue running even if UI clients disconnect.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        Trade Bot System                      │
└─────────────────────────────────────────────────────────────┘

┌──────────────┐      ┌──────────────┐      ┌──────────────┐
│   Ticker     │─────▶│    Redis     │◀─────│   Consumer   │
│  (Publisher) │      │   Pub/Sub    │      │  (Subscriber)│
└──────────────┘      └──────────────┘      └──────────────┘
     │                                              │
     │ Runs simulations                            │ WebSocket
     │ for DESK-001,                               │ endpoints
     │ DESK-002, etc.                              │
     │                                              ▼
     │ Publishes to:                       ┌──────────────┐
     │ portfolio.DESK-001                  │   Angular    │
     │ portfolio.DESK-002                  │      UI      │
     │ portfolio.DESK-003                  └──────────────┘
     │
     └──▶ Simulation never dies
         even if UI disconnects
```

## Components

### 1. Redis Service
- **Image**: `redis:7-alpine`
- **Port**: 6379
- **Purpose**: Central message broker for pub/sub
- **Channels**: `portfolio.{DESK_ID}` (e.g., `portfolio.DESK-001`)
- **Persistence**: Append-only file for data durability

### 2. Ticker Service (Publisher)
- **File**: `simulator/src/ticker.py`
- **Purpose**: Background service that runs simulations
- **Behavior**:
  - Initializes `SimulationManager` for fixed desk IDs (DESK-001, DESK-002, DESK-003)
  - Generates portfolio updates every 2 seconds
  - Publishes JSON updates to Redis channels
  - Continues running independently of client connections
- **Environment Variables**:
  - `REDIS_HOST`: Redis server hostname (default: `redis`)
  - `REDIS_PORT`: Redis port (default: `6379`)

### 3. Consumer Service (WebSocket Endpoint)
- **File**: `simulator/src/consumer.py`
- **Port**: 8000
- **Purpose**: WebSocket server that forwards Redis data to UI
- **Endpoints**:
  - `GET /`: Health check
  - `GET /health`: Detailed health status with active connections
  - `ws://host:8000/ws/portfolio/{portfolio_id}`: WebSocket stream
- **Behavior**:
  - Accepts WebSocket connections from UI
  - Subscribes to Redis channel for requested portfolio
  - Forwards real-time updates to connected clients
  - Manages connection lifecycle (connect/disconnect)
  - Automatically cleans up Redis subscriptions when no clients connected

### 4. Angular UI
- **Port**: 4200
- **Purpose**: Dashboard for viewing portfolio risk metrics
- **Connection**: WebSocket to consumer service via nginx proxy
- **Features**:
  - Portfolio selector (DESK-001, DESK-002, DESK-003)
  - Real-time risk grid with category grouping
  - Time-series charts (ECharts)
  - Auto-reconnect on disconnect

### 5. Redis Service Module
- **File**: `simulator/src/redis_service.py`
- **Purpose**: Shared Redis client wrapper
- **Features**:
  - Connection management
  - Publish/subscribe operations
  - Channel naming convention: `portfolio.{DESK_ID}`
  - Socket keepalive and health checks

## Key Benefits

### Before (Coupled Architecture)
❌ WebSocket endpoint owned `SimulationManager`
❌ Simulation died when UI disconnected
❌ No persistence between connections
❌ Single point of failure

### After (BFF Pattern)
✅ Simulations run independently in background
✅ UI disconnect doesn't affect simulation
✅ Multiple clients can connect to same portfolio
✅ Redis provides buffer between producer and consumers
✅ Scalable architecture (can add more tickers/consumers)

## Data Flow

1. **Ticker Service** runs continuous simulation loop:
   ```python
   update = sim.tick()
   redis.publish('portfolio.DESK-001', update.model_dump_json())
   ```

2. **Redis** broadcasts message to all subscribers of channel

3. **Consumer Service** receives from Redis and forwards:
   ```python
   for message in pubsub.listen():
       for websocket in active_connections:
           await websocket.send_text(message['data'])
   ```

4. **Angular UI** receives via WebSocket and updates dashboard

## Redis Channel Convention

```
portfolio.{DESK_ID}
```

Examples:
- `portfolio.DESK-001`
- `portfolio.DESK-002`
- `portfolio.DESK-003`

## Docker Compose Services

```yaml
services:
  redis:       # Message broker
  ticker:      # Simulation publisher
  consumer:    # WebSocket server
  ui:          # Angular dashboard
```

### Service Dependencies
```
redis (healthy)
  ├── ticker (depends on redis)
  └── consumer (depends on redis)
       └── ui (depends on consumer healthy)
```

## Running the System

### Full Stack (Recommended)
```bash
docker-compose up --build
```

### Individual Services (Development)

1. **Redis**:
   ```bash
   docker run -p 6379:6379 redis:7-alpine
   ```

2. **Ticker**:
   ```bash
   cd simulator
   export REDIS_HOST=localhost
   export REDIS_PORT=6379
   python -m src.ticker
   ```

3. **Consumer**:
   ```bash
   cd simulator
   export REDIS_HOST=localhost
   export REDIS_PORT=6379
   uvicorn src.consumer:app --host 0.0.0.0 --port 8000
   ```

4. **UI**:
   ```bash
   cd ui
   npm install
   npm start
   # Access at http://localhost:4200
   ```

## Testing the Pipeline

### 1. Check Redis is receiving messages
```bash
docker exec -it trade-bot-redis redis-cli
> SUBSCRIBE portfolio.DESK-001
```

### 2. Check consumer health
```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "active_channels": 1,
  "total_connections": 1,
  "channels": ["portfolio.DESK-001"]
}
```

### 3. WebSocket test client
```bash
python test_websocket.py
```

### 4. Monitor ticker logs
```bash
docker logs -f trade-bot-ticker
```

Expected output:
```
[DESK-001] Tick 30: PnL=$-2,345 DV01=$89,000 Rate=+1.23bps
[DESK-002] Tick 30: PnL=$5,678 DV01=$92,000 Rate=+1.23bps
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_HOST` | `localhost` | Redis server hostname |
| `REDIS_PORT` | `6379` | Redis server port |
| `PYTHONUNBUFFERED` | `1` | Disable Python output buffering |

### Fixed Desk IDs

Currently hardcoded in `simulator/src/ticker.py`:
```python
DESK_IDS = ["DESK-001", "DESK-002", "DESK-003"]
```

To add more desks, modify this list and rebuild the ticker service.

## Monitoring

### Active Connections
```bash
curl http://localhost:8000/health | jq
```

### Redis Pub/Sub Status
```bash
docker exec trade-bot-redis redis-cli CLIENT LIST
docker exec trade-bot-redis redis-cli PUBSUB CHANNELS
docker exec trade-bot-redis redis-cli PUBSUB NUMSUB portfolio.DESK-001
```

### Ticker Logs
```bash
docker logs trade-bot-ticker --tail 100 -f
```

## Troubleshooting

### Ticker not publishing
1. Check Redis connection: `docker logs trade-bot-ticker`
2. Verify Redis is healthy: `docker ps | grep redis`
3. Check environment variables: `docker inspect trade-bot-ticker | grep -A 5 Env`

### Consumer not receiving
1. Check Redis subscription: `docker exec -it trade-bot-redis redis-cli PUBSUB CHANNELS`
2. Verify consumer health: `curl http://localhost:8000/health`
3. Check consumer logs: `docker logs trade-bot-consumer`

### UI not updating
1. Check WebSocket connection in browser DevTools (Network tab → WS)
2. Verify nginx proxy: `docker exec trade-bot-ui cat /etc/nginx/nginx.conf`
3. Check UI logs: `docker logs trade-bot-ui`

## Future Enhancements

- [ ] Redis Streams instead of pub/sub for better reliability
- [ ] Persistent storage for historical data
- [ ] Authentication for WebSocket connections
- [ ] Dynamic desk ID configuration (env vars or config file)
- [ ] Horizontal scaling with multiple ticker instances
- [ ] Metrics and monitoring (Prometheus/Grafana)
- [ ] Circuit breaker for Redis connection failures
