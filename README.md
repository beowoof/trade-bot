# Trade Bot

A real-time rates trading risk simulator with Redis-based pub/sub streaming architecture (BFF pattern).

## Architecture

This project implements a **Backend-for-Frontend (BFF)** pattern using Redis pub/sub:

- **Ticker Service** (Publisher): Runs simulations continuously in the background for fixed desk IDs (DESK-001, DESK-002, DESK-003) and publishes updates to Redis channels
- **Redis**: Central message broker for pub/sub communication
- **AI Advisor** (Shadow Advisor): Analyzes market data and publishes trading recommendations
- **Consumer Service** (WebSocket Server): Subscribes to Redis channels (portfolio + advice) and forwards data to connected UI clients
- **Angular UI**: Real-time dashboard with AI advisor panel that connects via WebSocket

**Key Benefit**: Simulations and AI analysis continue running even when UI clients disconnect. See [ARCHITECTURE.md](ARCHITECTURE.md) for details.

## Project Structure

```
trade-bot/
├── simulator/              # Backend services
│   ├── src/
│   │   ├── main.py         # Original simulator (SimulationManager)
│   │   ├── models.py       # Data models
│   │   ├── ticker.py       # Background publisher service
│   │   ├── consumer.py     # WebSocket consumer service
│   │   └── redis_service.py # Redis client wrapper
│   ├── tests/              # Unit tests
│   └── README.md           # Detailed simulator documentation
├── agent/                  # AI Advisor service
│   ├── src/
│   │   ├── main.py         # Advisor service entry point
│   │   ├── models.py       # Pydantic models for advice
│   │   ├── advisor_engine.py # LangChain + Ollama integration
│   │   └── redis_listener.py # Background Redis listener
│   └── README.md           # Advisor documentation
├── ui/                     # Angular dashboard
│   ├── src/                # Angular source code
│   └── README.md           # UI documentation
├── test_websocket.py       # WebSocket test client
├── test_redis_pipeline.py  # Redis pipeline validation
├── docker-compose.yml      # Docker orchestration (5 services)
├── ARCHITECTURE.md         # Architecture documentation
└── README.md               # This file
```

## Quick Start

### Option 1: Docker (Recommended)

**Prerequisites:**
- Docker and Docker Compose installed
- **Ollama installed and running on host machine** (for AI advisor)
  ```bash
  brew install ollama
  ollama serve
  ollama pull llama3.1:8b-instruct-q4_K_M
  ```

Run the entire stack with Docker Compose:

```bash
docker-compose up --build
```

This will start 5 services:
1. **Redis** - Message broker on port 6379
2. **Ticker** - Background simulation publisher
3. **Consumer** - WebSocket server on `http://localhost:8000`
4. **Advisor** - AI analysis service (connects to Ollama on host)
5. **UI** - Angular dashboard on `http://localhost:4200`

Open your browser to `http://localhost:4200` to view the dashboard with AI advisor panel.

Monitor ticker logs:
```bash
docker logs -f trade-bot-ticker
```

Check consumer health:
```bash
curl http://localhost:8000/health | jq
```

To stop:
```bash
docker-compose down
```

### Option 2: Run Services Individually

#### 1. Start Redis

```bash
docker run -p 6379:6379 redis:7-alpine
```

#### 2. Start the Ticker Service

```bash
cd simulator
export REDIS_HOST=localhost
export REDIS_PORT=6379
python -m src.ticker
```

#### 3. Start the Consumer Service

```bash
cd simulator
export REDIS_HOST=localhost
export REDIS_PORT=6379
uvicorn src.consumer:app --host 0.0.0.0 --port 8000
```

The consumer will start on `http://localhost:8000`

#### 4. Start the UI (optional)

```bash
cd ui
npm install
npm start
```

The UI will start on `http://localhost:4200`

#### 5. Test the WebSocket Connection (optional)

First, install the test client dependencies:

```bash
pip install -r requirements-test-client.txt
```

Then in a separate terminal:

```bash
python test_websocket.py [portfolio_id]
```

Example:
```bash
# Use default portfolio ID (DESK-001)
python test_websocket.py

# Specify custom portfolio ID
python test_websocket.py TRADER-123
```

#### 6. Test Redis Pipeline (optional)

```bash
# Install test dependencies
pip install redis websockets aiohttp

# Run pipeline tests
python test_redis_pipeline.py
```

This will validate:
- Redis connection
- Redis pub/sub mechanism
- Ticker publishing to channels
- Consumer WebSocket endpoints
- Consumer health status

#### 7. Run Unit Tests

```bash
cd simulator
.venv/bin/python -m pytest -v --cov=src
```

## Docker

### Building Individual Services

Build the simulator:
```bash
docker build -t trade-bot-simulator ./simulator
```

Build the UI:
```bash
docker build -t trade-bot-ui ./ui
```

### Running Individual Containers

Run simulator:
```bash
docker run -p 8000:8000 trade-bot-simulator
```

Run UI:
```bash
docker run -p 4200:80 trade-bot-ui
```

### Docker Compose Commands

Start all services:
```bash
docker-compose up
```

Start in background:
```bash
docker-compose up -d
```

View logs:
```bash
docker-compose logs -f
```

Stop services:
```bash
docker-compose down
```

Rebuild and start:
```bash
docker-compose up --build
```

## WebSocket Test Client

The `test_websocket.py` script connects to the simulator and displays real-time updates:

- Portfolio-level metrics (total PnL, total DV01)
- Market basis point changes
- Individual group risk metrics (NPV, day PnL, DV01)
- Formatted table view of all trading groups

### Example Output

```
================================================================================
Update #5 - 2025-12-09T20:45:30.123456+00:00
================================================================================
Portfolio ID: DESK-001
Market Change: 2.45 bps

Total PnL: $12,450.75
Total DV01: $89,000

                              Group Details
Group ID     Category               NPV         Day PnL            DV01
--------------------------------------------------------------------------------
SCR-001      Screen          $125,450.25      $1,250.50      $50,000
ALC-001      Allocs           $95,230.10        $450.75      $10,000
...
```

## API Endpoints

### Consumer Service (localhost:8000)

#### WebSocket
- `ws://localhost:8000/ws/portfolio/{portfolio_id}` - Real-time portfolio updates
  - Subscribes to Redis channel `portfolio.{portfolio_id}`
  - Forwards updates from ticker service to connected clients
  - Multiple clients can connect to same portfolio

#### HTTP
- `GET /` - Root endpoint
- `GET /health` - Health check with connection stats
  ```json
  {
    "status": "healthy",
    "active_channels": 2,
    "total_connections": 3,
    "channels": ["portfolio.DESK-001", "portfolio.DESK-002"]
  }
  ```

### Redis Channels

- `portfolio.DESK-001` - Updates for DESK-001
- `portfolio.DESK-002` - Updates for DESK-002
- `portfolio.DESK-003` - Updates for DESK-003

The ticker service continuously publishes to these channels.

## Features

### Architecture
- **BFF Pattern**: Backend-for-Frontend with Redis pub/sub
- **Persistent Simulations**: Ticker runs independently of UI connections
- **Multiple Subscribers**: Multiple clients can watch the same portfolio
- **Scalable**: Easy to add more tickers or consumers

### Simulation
- **Real-time Updates**: WebSocket streaming every 2 seconds
- **Realistic Simulation**: Mean-reverting market model with Ornstein-Uhlenbeck process
- **Multiple Group Types**: Screen, Allocs, Fwd Fly, RX-UB Box, 3x6s, Junk, Cover Open
- **Faux Trading Behaviors**: Bid/offer bounce, position bleed
- **Mathematical Coherence**: PnL derived from DV01 and market movements

## Example Output

See [example_output.txt](example_output.txt) for a complete sample of the WebSocket test client output showing multiple updates.

## Development

See [simulator/README.md](simulator/README.md) for detailed documentation on the simulator implementation, testing, and architecture.

## Project Components

### Redis Service
Message broker for pub/sub architecture:
- Redis 7 Alpine image
- Persistent storage with append-only file
- Channels: `portfolio.{DESK_ID}`

### Ticker Service (`simulator/src/ticker.py`)
Background simulation publisher:
- Runs simulations for DESK-001, DESK-002, DESK-003
- Publishes updates to Redis channels every 2 seconds
- Independent of UI connections
- 8 trading groups across 7 categories
- Mean-reverting market simulation
- Realistic behaviors (bleed, bid/offer bounce)

### Consumer Service (`simulator/src/consumer.py`)
FastAPI WebSocket server:
- Subscribes to Redis channels
- Forwards updates to connected UI clients
- Manages WebSocket connections
- Health endpoint with connection stats
- Auto-cleanup of unused subscriptions

### SimulationManager (`simulator/src/main.py`)
Core simulation engine:
- 8 trading groups across 7 categories
- Mean-reverting market model (Ornstein-Uhlenbeck)
- PnL calculation from DV01 and market movements
- 28 unit tests with 89% coverage

### UI (`ui/`)
Angular 19 real-time dashboard:
- WebSocket connection with auto-reconnect
- Live risk metrics and PnL tracking
- Time-series charts with ECharts
- Responsive financial density theme
- Dockerized with multi-stage build (Node.js + nginx)

### Test Clients
- **`test_websocket.py`**: Simple WebSocket client for testing
- **`test_redis_pipeline.py`**: Comprehensive pipeline validation

## Files

```
trade-bot/
├── README.md                      # This file
├── docker-compose.yml             # Docker orchestration
├── test_websocket.py              # WebSocket test client
├── requirements-test-client.txt   # Test client dependencies
├── example_output.txt             # Sample output
├── simulator/                     # Simulator service
│   ├── src/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   └── models.py
│   ├── tests/
│   │   ├── test_models.py
│   │   └── test_simulation_manager.py
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── README.md
└── ui/                            # Angular UI
    ├── src/
    │   ├── app/
    │   │   ├── components/
    │   │   ├── services/
    │   │   ├── models/
    │   │   └── pipes/
    │   └── styles/
    ├── Dockerfile
    ├── nginx.conf
    ├── .dockerignore
    ├── package.json
    └── README.md
```
