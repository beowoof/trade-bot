from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import List
import asyncio
import random
import datetime
from .models import PortfolioUpdate, GroupSummary, RiskMetrics, GroupingCategory

app = FastAPI()

class SimulationManager:
    """Manages the state of the faux market"""

    def __init__(self, portfolio_id: str):
        self.portfolio_id = portfolio_id
        self.market_rate = 4.00  # 4% (400 bps)
        self.open_market_rate = 4.00
        self.groups = self._init_groups()
        self.tick_counter = 0

    def _init_groups(self) -> List[GroupSummary]:
        """Initialize groups with profile-aware starting values"""

        # Define group profiles based on spec
        group_configs = [
            {
                "group_id": "SCR-001",
                "category": "Screen",
                "dv01": 50000,  # High DV01 for directional risk
                "sensitivity_factor": 1.0,  # Full sensitivity to market
                "noise_profile": 0.01,  # Low noise
            },
            {
                "group_id": "ALC-001",
                "category": "Allocs",
                "dv01": 10000,  # Medium DV01
                "sensitivity_factor": 0.6,  # Partially hedged
                "noise_profile": 0.02,  # Low noise
            },
            {
                "group_id": "ALC-002",
                "category": "Allocs",
                "dv01": 15000,
                "sensitivity_factor": 0.7,
                "noise_profile": 0.02,
            },
            {
                "group_id": "FLY-001",
                "category": "Fwd Fly",
                "dv01": 500,  # Near-zero DV01
                "sensitivity_factor": 0.05,  # Low correlation to directional rates
                "noise_profile": 0.15,  # High noise (gamma/vega)
            },
            {
                "group_id": "BOX-001",
                "category": "RX-UB Box",
                "dv01": 200,  # Near-zero DV01
                "sensitivity_factor": 0.1,
                "noise_profile": 0.08,  # Medium noise
            },
            {
                "group_id": "3X6-001",
                "category": "3x6s",
                "dv01": 8000,
                "sensitivity_factor": 0.5,
                "noise_profile": 0.05,
            },
            {
                "group_id": "JNK-001",
                "category": "Junk",
                "dv01": 300,  # Very low DV01
                "sensitivity_factor": 0.2,
                "noise_profile": 0.03,
            },
            {
                "group_id": "COV-001",
                "category": "Cover Open",
                "dv01": 5000,
                "sensitivity_factor": 0.4,
                "noise_profile": 0.04,
            },
        ]

        groups = []
        for config in group_configs:
            # Round DV01 to nearest 100 for clean "risk runs"
            dv01 = round(config["dv01"] / 100) * 100

            # Start with reasonable NPV (±$100k to ±$1M range)
            start_npv = random.uniform(-500000, 500000)

            group = GroupSummary(
                group_id=config["group_id"],
                category=config["category"],
                metrics=RiskMetrics(
                    npv=start_npv,
                    day_pnl=0.0,  # Start of day
                    dv01=dv01,
                    cr01=random.uniform(100, 1000),  # Flair
                ),
                sensitivity_factor=config["sensitivity_factor"],
                noise_profile=config["noise_profile"],
                start_npv=start_npv,
                tick_count=0,
            )
            groups.append(group)

        return groups

    def _update_market_rate(self) -> float:
        """
        Apply mean-reverting random walk (Ornstein-Uhlenbeck process)
        Returns the change in bps
        """
        mean = 4.00  # Mean reversion target (4%)
        theta = 0.05  # Mean reversion speed
        sigma = 0.0003  # Volatility

        # Mean-reverting component
        mean_revert = (mean - self.market_rate) * theta

        # Random component
        random_shock = sigma * random.gauss(0, 1)

        # Calculate change
        delta_rate = mean_revert + random_shock

        # Clamp to max 0.005 (0.5 bps) per tick to avoid jumps
        delta_rate = max(-0.005, min(0.005, delta_rate))

        self.market_rate += delta_rate

        # Return change in bps
        return delta_rate * 100

    def _apply_faux_behaviors(self, group: GroupSummary, pnl_delta: float) -> float:
        """
        Apply specific faux trading behaviors to make simulation realistic
        """
        # 1. "The Bleed" - Junk category has constant negative drift
        if group.category == "Junk":
            pnl_delta -= 5.0  # $5 per tick bleed

        # 2. "Bid/Offer Bounce" - Allocs occasionally flip without DV01 changing
        if group.category == "Allocs" and random.random() < 0.05:  # 5% chance per tick
            # Random bounce ±$500 to ±$2000
            bounce = random.uniform(-2000, 2000)
            pnl_delta += bounce

        return pnl_delta

    def tick(self) -> PortfolioUpdate:
        """
        Execute one simulation tick:
        1. Update market rate
        2. Update each group's PnL based on DV01 * rate_change + noise
        3. Return new PortfolioUpdate
        """
        self.tick_counter += 1

        # 1. Update market
        delta_bps = self._update_market_rate()
        market_bps_change = (self.market_rate - self.open_market_rate) * 100

        # 2. Update groups
        for group in self.groups:
            group.tick_count += 1

            # Drift DV01 slightly (±1% chance per tick) to simulate active trading
            if random.random() < 0.01:
                drift_pct = random.uniform(-0.01, 0.01)
                new_dv01 = group.metrics.dv01 * (1 + drift_pct)
                # Round to nearest 100
                group.metrics.dv01 = round(new_dv01 / 100) * 100

            # Calculate PnL change
            # Note: Inverse relationship - rates up means long positions lose value
            # PnL_change = -(DV01 * delta_bps * sensitivity) + noise

            directional_pnl = -(group.metrics.dv01 * delta_bps * group.sensitivity_factor)

            # Add noise scaled by noise_profile
            noise = random.gauss(0, 1) * group.noise_profile * abs(group.metrics.dv01)

            pnl_delta = directional_pnl + noise

            # Apply faux behaviors
            pnl_delta = self._apply_faux_behaviors(group, pnl_delta)

            # Update day_pnl
            group.metrics.day_pnl += pnl_delta

            # Update NPV
            group.metrics.npv = group.start_npv + group.metrics.day_pnl

        # 3. Calculate aggregates
        total_pnl = sum(g.metrics.day_pnl for g in self.groups)
        total_dv01 = sum(g.metrics.dv01 for g in self.groups)

        return PortfolioUpdate(
            portfolio_id=self.portfolio_id,
            timestamp=datetime.datetime.now(datetime.timezone.utc),
            market_bps_change=market_bps_change,
            groups=self.groups,
            total_pnl=total_pnl,
            total_dv01=total_dv01,
        )


@app.websocket("/ws/portfolio/{portfolio_id}")
async def websocket_endpoint(websocket: WebSocket, portfolio_id: str):
    """WebSocket endpoint for streaming portfolio updates"""
    await websocket.accept()
    sim = SimulationManager(portfolio_id)

    try:
        while True:
            update = sim.tick()
            # Use model_dump_json() for high performance serialization
            await websocket.send_text(update.model_dump_json())
            await asyncio.sleep(2)

    except WebSocketDisconnect:
        print(f"Client {portfolio_id} disconnected")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {"status": "ok", "service": "rates-simulator"}


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}
