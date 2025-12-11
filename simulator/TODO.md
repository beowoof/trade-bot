# Technical Specification: Rates Risk Simulator

## 1\. System Architecture & Stack

  * **Runtime:** Python 3.13
  * **Package Management:** `uv` (managed via `pyproject.toml`)
  * **Server:** FastAPI (ASGI)
  * **Serialization:** Pydantic V2
  * **Protocol:** WebSocket (`/ws/portfolio/{portfolio_id}`)
  * **Concurrency:** `asyncio` event loop for the tick generator.

## 2\. Data Models (Pydantic)

The data model abstracts "Trades" away, treating "Groups" as the atomic unit of simulation. This significantly simplifies the compute load while maintaining visual fidelity.

```python
from pydantic import BaseModel, Field
from typing import List, Literal
from decimal import Decimal
import datetime

# The categories discussed previously
GroupingCategory = Literal[
    "Allocs", "Screen", "Fwd Fly", "RX-UB Box", "3x6s", "Junk", "Cover Open"
]

class RiskMetrics(BaseModel):
    """
    Standard risk metrics for a grouping.
    """
    npv: float = Field(..., description="Net Present Value (USD)")
    day_pnl: float = Field(..., description="Intraday Profit and Loss (USD)")
    dv01: float = Field(..., description="Dollar Value of a 1bp move in rates")
    cr01: float = Field(..., description="Credit Risk 01 (optional for flair)", default=0.0)

class GroupSummary(BaseModel):
    """
    Represents a single row in the trader's dashboard.
    """
    group_id: str
    category: GroupingCategory
    metrics: RiskMetrics
    
    # Hidden state used for simulation calculation, excluded from API response
    _sensitivity_factor: float = 0.0 # Multiplier for market volatility
    _noise_profile: float = 0.0      # Random walk volatility (Gamma/Vega proxy)

class PortfolioUpdate(BaseModel):
    """
    The payload pushed down the websocket.
    """
    portfolio_id: str
    timestamp: datetime.datetime
    market_bps_change: float = Field(..., description="Global market move basis points since open")
    groups: List[GroupSummary]
    total_pnl: float
    total_dv01: float
```

## 3\. Simulation Engine Logic

The simulator must maintain state. We do not simulate individual trades (swaps/futures). Instead, we initialize each **Group** with specific "Greeks" (sensitivities) and simulate a global market factor.

### 3.1. The "Hidden" Market State

The application must maintain a singleton or session-scoped `MarketState`.

  * **`current_yield_bps`**: The hypothetical 10y yield. Starts at e.g., 400.0 bps.
  * **`open_yield_bps`**: The yield at server start.

### 3.2. Group Initialization (The "Sensible" Logic)

When a session starts, generate `GroupSummary` objects with distinct risk profiles to mimic reality:

| Group | DV01 Profile | Noise Profile | Rationale |
| :--- | :--- | :--- | :--- |
| **Screen** | High (e.g., ±$50k) | Low | Directional risk. PnL moves strictly with rates. |
| **Allocs** | Medium (e.g., ±$10k) | Low | Client flow, partially hedged. |
| **Fwd Fly** | Low (\~$0) | High | Curve bet. PnL ignores rate direction but has high random variance (gamma). |
| **RX-UB Box**| Low (~$0) | Medium | Spread trade. Low correlation to directional rates. |
| **Junk** | Very Low | Low | Residual risk. |

### 3.3. The Tick Calculation Loop (2-Second Cadence)

Every 2 seconds, execute the `tick()` function:

1.  **Update Market:**

      * Apply a *Mean Reverting Random Walk* (Ornstein-Uhlenbeck) to `current_yield_bps`.
      * `delta_bps = (mean - current) * theta + sigma * random_normal()`
      * *Constraint:* Clamp movement to small increments (e.g., max 0.5 bps per tick) to avoid "jumps."

2.  **Update Groups:**
    For each group:

      * **Drift DV01:** Increment/Decrement `dv01` slightly (±1%) to simulate active trading.
      * **Calculate PnL:**
        $$PnL_{new} = PnL_{old} - (DV01 \times \Delta Yield_{tick}) + Noise$$
          * *Note:* The inverse relationship (Rates Up -\> Long PnL Down).
          * `Noise` is a random float scaled by `_noise_profile`.
      * **Recalculate NPV:** `NPV = Start_NPV + PnL`.

3.  **Aggregation:**

      * Sum `day_pnl` and `dv01` for the root `PortfolioUpdate` object.

## 4\. Implementation Spec (FastAPI)

### 4.1. `main.py` Structure

```python
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import asyncio
import random
from models import PortfolioUpdate, GroupSummary, RiskMetrics # Imported from step 2

app = FastAPI()

class SimulationManager:
    """Manages the state of the faux market"""
    def __init__(self):
        self.groups = self._init_groups()
        self.market_rate = 4.00 # 4%
    
    def _init_groups(self):
        # Initialize the list of GroupSummary with random but 'profile-aware' starting values
        # e.g., 'Screen' gets high DV01, 'Fwd Fly' gets near-zero DV01
        pass

    def tick(self) -> PortfolioUpdate:
        # 1. Jiggle the market rate
        # 2. Update each group's PnL based on (DV01 * rate_change) + noise
        # 3. Return the new Pydantic object
        pass

@app.websocket("/ws/portfolio/{portfolio_id}")
async def websocket_endpoint(websocket: WebSocket, portfolio_id: str):
    await websocket.accept()
    sim = SimulationManager()
    
    try:
        while True:
            update = sim.tick()
            # Use model_dump_json() for high performance serialization
            await websocket.send_text(update.model_dump_json())
            await asyncio.sleep(2)
            
    except WebSocketDisconnect:
        print(f"Client {portfolio_id} disconnected")
```

## 5\. Deployment / Run Configuration (`uv`)

Since you are using `uv`, the spec includes the `pyproject.toml` setup:

```toml
[project]
name = "rates-sim"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
    "fastapi>=0.110.0",
    "uvicorn>=0.29.0",
    "pydantic>=2.7.0"
]

[tool.uv]
dev-dependencies = []
```

**Command to Run:**
`uv run uvicorn src.main:app --reload`

## 6\. Specific "Faux" behaviors to implement

To ensure the user (the trader) feels "at home," implement these subtle behaviors in the calculation logic:

1.  **The "Bid/Offer" bounce:** Occasionally, for the "Allocs" group, flip the PnL slightly negative then positive without the DV01 changing. This simulates paying the spread and then earning it back.
2.  **The "Bleed":** For the "Junk" category, apply a tiny, constant negative drift to PnL ($5 per tick). This simulates the cost of carry/funding on inefficient positions.
3.  **Formatting:** Ensure the JSON response sends floats, but the frontend (if you are building one later) handles the formatting. However, for the Pydantic model, ensure `dv01` is rounded to nearest 100 to look like clean "risk runs".
