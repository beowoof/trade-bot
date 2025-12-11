from pydantic import BaseModel, Field, ConfigDict
from typing import List, Literal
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
    cr01: float = Field(default=0.0, description="Credit Risk 01 (optional for flair)")

class GroupSummary(BaseModel):
    """
    Represents a single row in the trader's dashboard.
    """
    model_config = ConfigDict(arbitrary_types_allowed=True)

    group_id: str
    category: GroupingCategory
    metrics: RiskMetrics

    # Internal state (not serialized by default)
    sensitivity_factor: float = Field(default=0.0, exclude=True)
    noise_profile: float = Field(default=0.0, exclude=True)
    start_npv: float = Field(default=0.0, exclude=True)
    tick_count: int = Field(default=0, exclude=True)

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
