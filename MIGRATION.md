# Migration Guide: Monolithic to BFF Architecture

## Overview

This document explains the architectural changes from the original monolithic WebSocket design to the new BFF (Backend-for-Frontend) pattern with Redis streaming.

## What Changed

### Before: Monolithic Architecture
```
┌─────────────────────────────────────┐
│         Simulator Service           │
│  ┌─────────────────────────────┐   │
│  │   WebSocket Endpoint        │   │
│  │   /ws/portfolio/{id}        │   │
│  │         │                   │   │
│  │         ▼                   │   │
│  │   SimulationManager         │   │
│  │   • Owns simulation state   │   │
│  │   • Dies on disconnect      │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
            │
            ▼
    ┌──────────────┐
    │  Angular UI  │
    └──────────────┘
```

**Problems:**
- Simulation dies when UI disconnects
- Each WebSocket connection creates a new simulation
- No persistence between connections
- Single point of failure

### After: BFF with Redis Streaming
```
┌──────────────────────────────────────────────────────────────┐
│                    Ticker Service                            │
│  Runs independently, publishes to Redis                      │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐   │
│  │ DESK-001 Sim │   │ DESK-002 Sim │   │ DESK-003 Sim │   │
│  └──────┬───────┘   └──────┬───────┘   └──────┬───────┘   │
└─────────┼──────────────────┼──────────────────┼───────────┘
          │                  │                  │
          ▼                  ▼                  ▼
    ┌─────────────────────────────────────────────────┐
    │              Redis Pub/Sub                      │
    │  Channels: portfolio.DESK-001,                  │
    │            portfolio.DESK-002,                  │
    │            portfolio.DESK-003                   │
    └─────────────────┬───────────────────────────────┘
                      │
                      ▼
    ┌─────────────────────────────────────────────────┐
    │           Consumer Service                      │
    │  WebSocket Endpoints: /ws/portfolio/{id}        │
    │  • Subscribes to Redis                          │
    │  • Forwards to UI clients                       │
    │  • Multiple clients per portfolio               │
    └─────────────────┬───────────────────────────────┘
                      │
                      ▼
              ┌──────────────┐
              │  Angular UI  │
              └──────────────┘
```

**Benefits:**
- Simulations run continuously, independent of UI
- UI disconnect doesn't affect simulation
- Multiple clients can watch same portfolio
- Redis provides buffering and decoupling
- Easy to scale horizontally

## File Changes

### New Files Created

1. **`simulator/src/redis_service.py`** (67 lines)
   - Redis client wrapper
   - Pub/sub operations
   - Connection management
   - Channel naming convention

2. **`simulator/src/ticker.py`** (125 lines)
   - Background simulation service
   - Publishes to Redis channels
   - Runs for fixed desk IDs: DESK-001, DESK-002, DESK-003
   - Independent lifecycle

3. **`simulator/src/consumer.py`** (186 lines)
   - FastAPI WebSocket server
   - Subscribes to Redis channels
   - Forwards updates to UI clients
   - Connection lifecycle management
   - Health endpoint with stats

4. **`ARCHITECTURE.md`**
   - Comprehensive architecture documentation
   - Component descriptions
   - Data flow diagrams
   - Troubleshooting guide

5. **`test_redis_pipeline.py`**
   - End-to-end pipeline testing
   - Validates Redis connection
   - Tests pub/sub mechanism
   - Verifies ticker and consumer

### Modified Files

1. **`simulator/src/__init__.py`**
   - Added exports for `RedisService` and `consumer_app`

2. **`simulator/pyproject.toml`**
   - Added `redis>=5.0.0` dependency

3. **`simulator/requirements.txt`**
   - Added `redis>=5.0.0` dependency

4. **`docker-compose.yml`**
   - Changed from 2 services to 4 services:
     - Added `redis` service
     - Split `simulator` into `ticker` and `consumer`
     - Updated `ui` to depend on `consumer` instead of `simulator`

5. **`ui/nginx.conf`**
   - Updated proxy from `simulator:8000` to `consumer:8000`

6. **`README.md`**
   - Updated architecture overview
   - Added Redis-specific documentation
   - Updated quick start instructions
   - Added testing section

### Unchanged Files

- **`simulator/src/main.py`**: SimulationManager unchanged (core logic preserved)
- **`simulator/src/models.py`**: Data models unchanged
- **`simulator/tests/`**: All existing tests still work
- **`ui/src/`**: Angular app unchanged (same WebSocket endpoint)

## Docker Compose Services

### Before
```yaml
services:
  simulator:  # WebSocket + Simulation
  ui:         # Angular dashboard
```

### After
```yaml
services:
  redis:      # Message broker
  ticker:     # Background simulation publisher
  consumer:   # WebSocket server
  ui:         # Angular dashboard
```

## Environment Variables

### New Variables

| Variable | Default | Used By | Description |
|----------|---------|---------|-------------|
| `REDIS_HOST` | `localhost` | ticker, consumer | Redis server hostname |
| `REDIS_PORT` | `6379` | ticker, consumer | Redis server port |

## API Changes

### WebSocket Endpoint (Unchanged)
```
ws://localhost:8000/ws/portfolio/{portfolio_id}
```

The endpoint URL **remains the same**. The only difference is:
- **Before**: Endpoint created new simulation
- **After**: Endpoint subscribes to existing simulation via Redis

### New HTTP Endpoints

**Consumer Health Endpoint**:
```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "status": "healthy",
  "active_channels": 2,
  "total_connections": 3,
  "channels": ["portfolio.DESK-001", "portfolio.DESK-002"]
}
```

## Testing Changes

### Before
```bash
# Start simulator
cd simulator
uvicorn src.main:app

# Connect WebSocket
python test_websocket.py
```

### After
```bash
# Start Redis
docker run -p 6379:6379 redis:7-alpine

# Start ticker
cd simulator
export REDIS_HOST=localhost
python -m src.ticker

# Start consumer
cd simulator
export REDIS_HOST=localhost
uvicorn src.consumer:app

# Connect WebSocket (same as before)
python test_websocket.py

# Test entire pipeline
python test_redis_pipeline.py
```

## Deployment Differences

### Development (Local)

**Before**: 1 terminal
```bash
uvicorn src.main:app
```

**After**: 3 terminals
```bash
# Terminal 1: Redis
docker run -p 6379:6379 redis:7-alpine

# Terminal 2: Ticker
python -m src.ticker

# Terminal 3: Consumer
uvicorn src.consumer:app
```

### Production (Docker Compose)

**Before**:
```bash
docker-compose up  # 2 services
```

**After**:
```bash
docker-compose up  # 4 services
```

Same command, more services running behind the scenes.

## Backward Compatibility

### Breaking Changes
None for external clients! The WebSocket endpoint remains:
```
ws://localhost:8000/ws/portfolio/{portfolio_id}
```

### Internal Changes
- Simulator service split into ticker + consumer
- Redis now required for operation
- Environment variables needed for Redis connection

## Configuration Changes

### Fixed Desk IDs

The ticker service runs simulations for these fixed desk IDs:
```python
DESK_IDS = ["DESK-001", "DESK-002", "DESK-003"]
```

To add more desks, modify `simulator/src/ticker.py`:
```python
async def main():
    DESK_IDS = ["DESK-001", "DESK-002", "DESK-003", "DESK-004"]
    ticker = TickerService(desk_ids=DESK_IDS, tick_interval=2.0)
    await ticker.start()
```

## Monitoring Changes

### Before
```bash
# Check simulator logs
docker logs trade-bot-simulator
```

### After
```bash
# Check ticker logs (simulations)
docker logs -f trade-bot-ticker

# Check consumer logs (WebSocket connections)
docker logs -f trade-bot-consumer

# Check Redis
docker exec trade-bot-redis redis-cli PUBSUB CHANNELS
docker exec trade-bot-redis redis-cli PUBSUB NUMSUB portfolio.DESK-001

# Check consumer health
curl http://localhost:8000/health | jq
```

## Performance Implications

### Latency
- **Before**: Direct WebSocket → Simulation (minimal latency)
- **After**: Simulation → Redis → Consumer → WebSocket (adds ~1-5ms)

### Resource Usage
- **Before**: 1 simulation per WebSocket connection
- **After**: Fixed simulations (3 by default), shared across all connections

### Scalability
- **Before**: Limited by single process
- **After**: Can scale ticker and consumer services independently

## Troubleshooting

### Simulation Not Running
**Before**: Check if WebSocket client is connected
**After**: Check ticker service logs
```bash
docker logs trade-bot-ticker
```

### No Data Received
**Before**: Check simulator service
**After**: Check Redis connection and consumer service
```bash
# Test Redis
docker exec trade-bot-redis redis-cli SUBSCRIBE portfolio.DESK-001

# Test consumer
curl http://localhost:8000/health
```

## Rollback Plan

To rollback to the monolithic architecture:

1. Stop all services:
   ```bash
   docker-compose down
   ```

2. Checkout previous commit:
   ```bash
   git checkout <previous-commit>
   ```

3. Rebuild and start:
   ```bash
   docker-compose up --build
   ```

Alternatively, use the original `main.py` directly:
```bash
cd simulator
uvicorn src.main:app
```

## Next Steps

Recommended enhancements:
1. Redis Streams (instead of pub/sub) for better reliability
2. Persistent storage for historical data
3. Authentication for WebSocket connections
4. Dynamic desk ID configuration
5. Horizontal scaling with multiple ticker instances
6. Metrics and monitoring (Prometheus/Grafana)

## Questions?

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed architecture documentation.
