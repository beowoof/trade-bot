"""
Data models for the AI advisor service.
"""
from pydantic import BaseModel, Field
from typing import List, Literal
from datetime import datetime


# Sentiment types
SentimentType = Literal["BULLISH", "BEARISH", "NEUTRAL", "WARNING"]

# Action recommendations
ActionType = Literal[
    "REDUCE_RISK",
    "INCREASE_RISK",
    "REBALANCE",
    "HOLD",
    "HEDGE",
    "TAKE_PROFIT"
]


class MarketAdvice(BaseModel):
    """
    Structured output from the AI advisor.
    This is published to Redis advice.{portfolio_id} channel.
    """
    portfolio_id: str = Field(..., description="Portfolio identifier")
    timestamp: str = Field(..., description="ISO 8601 timestamp of analysis")
    analysis_period: str = Field(
        default="60s",
        description="Time window analyzed (e.g., '60s', '5m')"
    )
    headline: str = Field(
        ...,
        description="Brief summary headline (max 100 chars)",
        max_length=100
    )
    sentiment: SentimentType = Field(
        ...,
        description="Overall market sentiment assessment"
    )
    confidence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence in recommendation (0.0 to 1.0)"
    )
    key_observations: List[str] = Field(
        ...,
        description="List of 2-4 key market observations",
        min_length=1,
        max_length=5
    )
    recommended_action: ActionType = Field(
        ...,
        description="Recommended action type"
    )
    action_detail: str = Field(
        ...,
        description="Specific actionable recommendation",
        max_length=300
    )

    class Config:
        json_schema_extra = {
            "example": {
                "portfolio_id": "DESK-001",
                "timestamp": "2025-12-09T21:05:00Z",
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
        }


class MarketSnapshot(BaseModel):
    """
    Internal model for tracking current market state.
    This is continuously updated by the listener thread.
    """
    portfolio_id: str
    timestamp: datetime
    total_pnl: float
    total_dv01: float
    market_bps_change: float
    groups: dict  # group_id -> metrics dict

    # Derived stats
    pnl_1min_high: float = 0.0
    pnl_1min_low: float = 0.0
    pnl_velocity: float = 0.0  # Change rate in $/s
    dv01_change_pct: float = 0.0


class HistoryBuffer(BaseModel):
    """
    Rolling buffer of recent market updates.
    """
    max_size: int = 30  # 60 seconds at 2s intervals
    snapshots: List[MarketSnapshot] = Field(default_factory=list)

    def add(self, snapshot: MarketSnapshot) -> None:
        """Add snapshot and maintain max size."""
        self.snapshots.append(snapshot)
        if len(self.snapshots) > self.max_size:
            self.snapshots.pop(0)

    def get_pnl_range(self) -> tuple[float, float]:
        """Return (min, max) PnL over buffer period."""
        if not self.snapshots:
            return (0.0, 0.0)
        pnls = [s.total_pnl for s in self.snapshots]
        return (min(pnls), max(pnls))

    def get_pnl_trend(self) -> str:
        """Describe PnL trend over buffer."""
        if len(self.snapshots) < 2:
            return "STABLE"

        first_pnl = self.snapshots[0].total_pnl
        last_pnl = self.snapshots[-1].total_pnl
        change = last_pnl - first_pnl

        if abs(change) < 1000:  # Less than $1k change
            return "STABLE"
        elif change > 0:
            return "RISING"
        else:
            return "FALLING"
