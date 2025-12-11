# AI Rates Advisor

Local AI-powered trading advisor using Ollama and LangChain. Implements the "Shadow Advisor" pattern to provide intelligent risk management recommendations without blocking real-time data streams.

## Architecture

The advisor operates **beside** the data flow, not in it:

```
Ticker → Redis (portfolio.*) → Consumer → UI
           ↓
        Advisor
           ↓
       Redis (advice.*) → Consumer → UI
```

### Key Components

1. **Redis Listener Thread**: Continuously consumes `portfolio.{id}` updates, maintains rolling 60s history buffer
2. **Analysis Loop**: Runs every 10s (configurable), generates AI recommendations only when needed
3. **LangChain + Ollama**: Structured output generation with Pydantic validation
4. **Redis Publisher**: Publishes advice to `advice.{id}` channel

## Prerequisites

### 1. Install Ollama

```bash
# macOS
brew install ollama

# Start Ollama service
ollama serve
```

### 2. Pull the LLM Model

```bash
# Recommended: Llama 3.1 8B (optimized for M3 Metal)
ollama pull llama3.1:8b-instruct-q4_K_M

# Alternative: Phi 3.5 (smaller, faster, less capable)
ollama pull phi3.5:3.8b
```

### 3. Verify Ollama

```bash
# Test the model
ollama run llama3.1:8b-instruct-q4_K_M "What is DV01 in rates trading?"
```

## Installation

```bash
cd agent
uv sync
```

Or with pip:

```bash
cd agent
pip install -r requirements.txt
```

## Running the Advisor

### Option 1: Local Development (Recommended for GPU Access)

Run Redis and ticker in Docker, but run the advisor natively for better GPU access:

```bash
# Terminal 1: Start Redis + Ticker + Consumer
docker-compose up redis ticker consumer

# Terminal 2: Start Advisor (native, accesses Metal GPU)
cd agent
export REDIS_HOST=localhost
export REDIS_PORT=6379
export PORTFOLIO_ID=DESK-001
uv run python -m src.main
```

### Option 2: Docker (if GPU passthrough configured)

```bash
docker-compose up
```

## Configuration

Environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_HOST` | `localhost` | Redis server hostname |
| `REDIS_PORT` | `6379` | Redis server port |
| `PORTFOLIO_ID` | `DESK-001` | Portfolio to monitor |
| `ANALYSIS_INTERVAL` | `10` | Seconds between analysis runs |
| `OLLAMA_MODEL` | `llama3.1:8b-instruct-q4_K_M` | Ollama model name |

## How It Works

### 1. Data Collection (Listener Thread)

The listener runs continuously in a background thread:

- Subscribes to `portfolio.{id}` Redis channel
- Updates in-memory `latest_snapshot` on every tick (2s interval)
- Maintains rolling buffer of last 30 ticks (60 seconds)
- Calculates derived statistics (PnL velocity, range, trends)

### 2. Analysis Decision (Main Loop)

Every 10 seconds, the main loop checks if analysis is needed:

**Triggers:**
- PnL changed by >5% since last analysis
- DV01 changed by >10%
- More than 30s since last analysis
- No previous analysis exists

**If no trigger**: Skip analysis to avoid "jittery" advice

### 3. AI Inference (LangChain + Ollama)

When analysis is triggered:

1. **Snapshot current state**: Grab latest market data + 60s history
2. **Build prompt**: Include persona, market context, trends, group breakdown
3. **LLM inference**: ~5 seconds for Llama 3.1 8B on M3
4. **Parse output**: Pydantic validation ensures valid JSON structure
5. **Publish**: Send to `advice.{id}` Redis channel

### 4. Prompt Engineering

The advisor uses a **conservative Senior Risk Manager persona**:

```
You are a Senior Risk Manager at a rates trading desk. You are conservative,
laconic, and hate losing money. Only recommend intervention if risk limits are
breached or the strategy is fundamentally broken.
```

**Key stability features:**
- Includes 60s trend data (not just current snapshot)
- Threshold-based recommendations (only act on >$10k loss or extreme DV01)
- Low temperature (0.3) for consistent outputs
- Explicit instruction to recommend HOLD if portfolio is stable

## Output Format

The advisor publishes JSON to `advice.{portfolio_id}`:

```json
{
  "portfolio_id": "DESK-001",
  "timestamp": "2025-12-11T21:05:00Z",
  "analysis_period": "60s",
  "headline": "Risk Warning: Curve Flattening Exposure",
  "sentiment": "BEARISH",
  "confidence_score": 0.85,
  "key_observations": [
    "Screen positions have bled $50k in the last minute.",
    "The 2s/10s curve is flattening, hurting your 'Fwd Fly' structure."
  ],
  "recommended_action": "REDUCE_RISK",
  "action_detail": "Cut 'Screen' DV01 by 50% immediately. Hold 'Allocs'."
}
```

### Fields

- `sentiment`: `BULLISH` | `BEARISH` | `NEUTRAL` | `WARNING`
- `recommended_action`: `REDUCE_RISK` | `INCREASE_RISK` | `REBALANCE` | `HOLD` | `HEDGE` | `TAKE_PROFIT`
- `confidence_score`: 0.0 to 1.0 (how confident the model is)
- `key_observations`: 1-5 bullet points explaining the analysis
- `action_detail`: Specific recommendation (max 300 chars)

## Performance

**On Apple M3 Metal:**
- Model loading: ~2-3s (one-time)
- Inference time: ~5-7s per analysis
- Memory usage: ~6GB VRAM (for 8B model)
- Token throughput: ~40-60 tokens/sec

## Monitoring

View advisor logs:

```bash
# If running natively
uv run python -m src.main

# If running in Docker
docker logs -f trade-bot-advisor
```

Example output:

```
2025-12-11 21:05:00 - Started Redis listener for DESK-001
2025-12-11 21:05:02 - Received initial data: PnL=$5,230, DV01=$89,000
2025-12-11 21:05:10 - Running analysis for DESK-001 (PnL=$4,180)
2025-12-11 21:05:15 - Generated advice: Risk Warning: Curve Flattening [BEARISH, confidence=0.85]
2025-12-11 21:05:15 - Published advice to advice.DESK-001
```

## Troubleshooting

### Ollama not found

```bash
brew install ollama
ollama serve
```

### Model not found

```bash
ollama pull llama3.1:8b-instruct-q4_K_M
ollama list  # Verify installation
```

### Slow inference (>10s)

Try a smaller model:

```bash
ollama pull phi3.5:3.8b
export OLLAMA_MODEL=phi3.5:3.8b
```

### No market data received

Ensure ticker is publishing:

```bash
# Check Redis
redis-cli
SUBSCRIBE portfolio.DESK-001
# Should see messages every 2s
```

### Invalid JSON output from LLM

The Pydantic output parser should handle this, but if it persists:
- Try increasing temperature slightly (edit `advisor_engine.py`)
- Switch to a more capable model
- Check Ollama version (update if <0.1.40)

## Development

### Project Structure

```
agent/
├── src/
│   ├── __init__.py
│   ├── main.py             # Service entry point
│   ├── models.py           # Pydantic models
│   ├── redis_listener.py   # Background thread listener
│   └── advisor_engine.py   # LangChain + Ollama integration
├── tests/                  # Unit tests (TBD)
├── pyproject.toml          # uv project config
└── README.md               # This file
```

### Testing

```bash
cd agent
uv run pytest -v
```

## Next Steps

1. **Integrate with UI**: Add advisor panel to Angular dashboard
2. **Update Consumer**: Subscribe to `advice.*` channels
3. **Add persistence**: Log advice to database for historical analysis
4. **Multi-portfolio**: Run separate advisor instances for each desk
5. **Fine-tuning**: Create custom rates-trading fine-tuned model

## Model Selection Notes

### Llama 3.1 8B (Recommended)
- **Pros**: Good financial reasoning, stable outputs, fits in M3 VRAM
- **Cons**: ~5-7s inference time
- **Best for**: Production use

### Phi 3.5 3.8B (Fast Alternative)
- **Pros**: 2-3s inference, lower memory
- **Cons**: Less sophisticated financial knowledge
- **Best for**: Development/testing

### Llama 3.1 70B (Enterprise)
- **Pros**: Excellent reasoning, very stable
- **Cons**: Requires 40GB+ VRAM, slow on M3
- **Best for**: Cloud deployment with A100 GPUs
