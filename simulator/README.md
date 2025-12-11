# Rates Risk Simulator

A FastAPI-based WebSocket service that simulates real-time rates trading risk metrics.

## Features

- Real-time portfolio risk updates via WebSocket
- Mean-reverting market simulation (Ornstein-Uhlenbeck process)
- Multiple trading group categories with distinct risk profiles
- Realistic trading behaviors (bid/offer bounce, bleed on junk positions)
- Mathematically coherent PnL derived from DV01 and market movements

## Project Structure

```
simulator/
├── src/
│   ├── __init__.py
│   ├── main.py          # FastAPI app and SimulationManager
│   └── models.py        # Pydantic data models
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   └── test_simulation_manager.py
├── Dockerfile           # Docker configuration
├── .dockerignore        # Docker ignore patterns
├── pyproject.toml       # uv project configuration
├── requirements.txt     # Pip-compatible requirements
└── README.md
```

## Installation

### Option 1: Docker (Recommended)

Run with Docker:

```bash
# From project root
docker-compose up simulator

# Or build and run individually
cd simulator
docker build -t trade-bot-simulator .
docker run -p 8000:8000 trade-bot-simulator
```

The service will start on `http://localhost:8000`

### Option 2: Local Development

This project uses `uv` for package management:

```bash
cd simulator
uv sync
```

Or with pip:

```bash
cd simulator
pip install -r requirements.txt
```

## Running the Service

### With Docker

```bash
docker-compose up simulator
```

### With uv (local)

```bash
uv run uvicorn src.main:app --reload
```

The service will start on `http://localhost:8000`

## Running Tests

Run the test suite with pytest:

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src --cov-report=term-missing

# Run specific test file
uv run pytest tests/test_models.py

# Run with verbose output
uv run pytest -v
```

## API Endpoints

### WebSocket

- `ws://localhost:8000/ws/portfolio/{portfolio_id}` - Stream portfolio updates every 2 seconds

### HTTP

- `GET /` - Root endpoint
- `GET /health` - Health check

## WebSocket Message Format

The WebSocket sends `PortfolioUpdate` messages in JSON format every 2 seconds:

```json
{
  "portfolio_id": "DESK-001",
  "timestamp": "2025-12-09T10:30:00Z",
  "market_bps_change": 2.5,
  "groups": [
    {
      "group_id": "SCR-001",
      "category": "Screen",
      "metrics": {
        "npv": 125000.50,
        "day_pnl": 1250.00,
        "dv01": 50000,
        "cr01": 500.0
      }
    }
  ],
  "total_pnl": 5000.00,
  "total_dv01": 90000
}
```

## Testing with wscat

```bash
npm install -g wscat
wscat -c ws://localhost:8000/ws/portfolio/DESK-001
```

## Group Categories

The simulator creates groups with these profiles:

| Category | DV01 Profile | Behavior |
|----------|-------------|----------|
| Screen | High (±$50k) | Directional risk, PnL moves with rates |
| Allocs | Medium (±$10k-15k) | Client flow, partially hedged, bid/offer bounce |
| Fwd Fly | Low (~$500) | Curve bet, high gamma (noise) |
| RX-UB Box | Low (~$200) | Spread trade, medium noise |
| 3x6s | Medium (~$8k) | Forward rate agreements |
| Junk | Very Low (~$300) | Residual risk, constant bleed |
| Cover Open | Medium (~$5k) | Open position coverage |

## Simulation Details

- Market rate starts at 4.00% (400 bps)
- Mean-reverting random walk with max 0.5 bps per tick
- Inverse price/yield relationship: rates up → long PnL down
- DV01 values rounded to nearest $100
- Junk positions bleed $5 per tick
- Allocs have 5% chance per tick of bid/offer bounce (±$500-2000)
