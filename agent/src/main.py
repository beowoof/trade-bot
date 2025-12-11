"""
Main entry point for the AI Rates Advisor service.

This service implements the "Shadow Advisor" pattern:
1. Listens to portfolio updates from Redis (portfolio.{id})
2. Maintains rolling history buffer
3. Periodically runs AI analysis (every N seconds)
4. Publishes advice to Redis (advice.{id})
"""
import asyncio
import json
import logging
import os
import signal
import sys
from typing import Optional
from datetime import datetime, timezone

import redis

from .redis_listener import RedisMarketListener
from .advisor_engine import AdvisorEngine
from .models import MarketSnapshot, MarketAdvice

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class AdvisorService:
    """
    Main advisor service coordinator.
    Manages Redis connections, listener thread, and analysis loop.
    """

    def __init__(
        self,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        portfolio_id: str = "DESK-001",
        analysis_interval: int = 10,  # seconds
        ollama_model: str = "llama3.1:8b-instruct-q4_K_M",
        ollama_base_url: str = "http://localhost:11434"
    ):
        """
        Initialize the advisor service.

        Args:
            redis_host: Redis server hostname
            redis_port: Redis server port
            portfolio_id: Portfolio to monitor
            analysis_interval: Seconds between AI analysis runs
            ollama_model: Ollama model name
            ollama_base_url: Ollama server URL
        """
        self.redis_host = redis_host
        self.redis_port = redis_port
        self.portfolio_id = portfolio_id
        self.analysis_interval = analysis_interval

        # Redis clients
        self.redis_client: Optional[redis.Redis] = None
        self.listener: Optional[RedisMarketListener] = None

        # AI engine
        self.advisor_engine = AdvisorEngine(
            model_name=ollama_model,
            ollama_base_url=ollama_base_url
        )

        # State tracking
        self.last_advice: Optional[MarketAdvice] = None
        self.last_analysis_time: Optional[datetime] = None
        self.running = False

        logger.info(
            f"Initialized AdvisorService for {portfolio_id} "
            f"(analysis interval: {analysis_interval}s, Ollama: {ollama_base_url})"
        )

    async def start(self) -> None:
        """Start the advisor service."""
        logger.info("Starting Advisor Service...")

        try:
            # Connect to Redis
            self.redis_client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                decode_responses=False  # We handle JSON encoding
            )
            self.redis_client.ping()
            logger.info(f"Connected to Redis at {self.redis_host}:{self.redis_port}")

            # Start listener thread
            self.listener = RedisMarketListener(
                redis_client=self.redis_client,
                portfolio_id=self.portfolio_id
            )
            self.listener.start()

            # Wait for initial data
            logger.info("Waiting for initial market data...")
            await self._wait_for_initial_data()

            # Start analysis loop
            self.running = True
            logger.info(f"Starting analysis loop (every {self.analysis_interval}s)")
            await self._analysis_loop()

        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
        except Exception as e:
            logger.error(f"Service error: {e}", exc_info=True)
        finally:
            await self.stop()

    async def stop(self) -> None:
        """Stop the advisor service."""
        logger.info("Stopping Advisor Service...")
        self.running = False

        if self.listener:
            self.listener.stop()

        if self.redis_client:
            self.redis_client.close()

        logger.info("Advisor Service stopped")

    async def _wait_for_initial_data(self, timeout: int = 30) -> None:
        """Wait for initial market snapshot with timeout."""
        start = asyncio.get_event_loop().time()

        while asyncio.get_event_loop().time() - start < timeout:
            snapshot = self.listener.get_latest_snapshot()
            if snapshot is not None:
                logger.info(
                    f"Received initial data: PnL=${snapshot.total_pnl:.0f}, "
                    f"DV01=${snapshot.total_dv01:.0f}"
                )
                return

            await asyncio.sleep(1)

        raise TimeoutError(
            f"No market data received after {timeout}s. "
            f"Is the ticker publishing to portfolio.{self.portfolio_id}?"
        )

    async def _analysis_loop(self) -> None:
        """Main analysis loop - runs periodically."""
        while self.running:
            try:
                await self._run_analysis()
            except Exception as e:
                logger.error(f"Analysis error: {e}", exc_info=True)

            # Sleep until next analysis
            await asyncio.sleep(self.analysis_interval)

    async def _run_analysis(self) -> None:
        """
        Run single analysis cycle.

        Steps:
        1. Check if analysis is needed (based on market changes)
        2. Get current snapshot and history
        3. Generate advice using AI
        4. Publish to Redis
        """
        snapshot = self.listener.get_latest_snapshot()
        history = self.listener.get_history()

        if snapshot is None:
            logger.warning("No snapshot available, skipping analysis")
            return

        # Check if analysis is needed
        if not self._should_analyze(snapshot):
            logger.debug("No significant market changes, skipping analysis")
            return

        logger.info(
            f"Running analysis for {self.portfolio_id} "
            f"(PnL=${snapshot.total_pnl:.0f})"
        )

        # Generate advice (this takes ~5s for LLM inference)
        advice = self.advisor_engine.generate_advice(snapshot, history)

        if advice is None:
            logger.warning("Failed to generate advice")
            return

        # Publish to Redis
        await self._publish_advice(advice)

        # Update state
        self.last_advice = advice
        self.last_analysis_time = datetime.now(timezone.utc)

    def _should_analyze(self, snapshot: MarketSnapshot) -> bool:
        """
        Determine if new analysis is needed based on market changes.

        Returns True if:
        - No previous analysis exists
        - PnL has changed by >5% since last analysis
        - DV01 has changed by >10%
        - More than 30s since last analysis
        """
        if self.last_advice is None:
            return True

        # Time-based trigger
        if self.last_analysis_time:
            time_since_last = (
                datetime.now(timezone.utc) - self.last_analysis_time
            ).total_seconds()
            if time_since_last > 30:
                logger.debug("Time-based analysis trigger (>30s)")
                return True

        # PnL-based trigger (get baseline from history)
        history = self.listener.get_history()
        if history.snapshots:
            baseline_pnl = history.snapshots[0].total_pnl
            if baseline_pnl != 0:
                pnl_change_pct = abs(
                    (snapshot.total_pnl - baseline_pnl) / baseline_pnl * 100
                )
                if pnl_change_pct > 5.0:
                    logger.debug(f"PnL change trigger ({pnl_change_pct:.1f}%)")
                    return True

        # DV01-based trigger
        if snapshot.dv01_change_pct > 10.0:
            logger.debug(f"DV01 change trigger ({snapshot.dv01_change_pct:.1f}%)")
            return True

        return False

    async def _publish_advice(self, advice: MarketAdvice) -> None:
        """Publish advice to Redis channel."""
        try:
            channel = f"advice.{self.portfolio_id}"
            message = advice.model_dump_json()

            self.redis_client.publish(channel, message)

            logger.info(
                f"Published advice to {channel}: "
                f"{advice.headline} [{advice.recommended_action}]"
            )

        except Exception as e:
            logger.error(f"Failed to publish advice: {e}", exc_info=True)


async def main() -> None:
    """Main entry point."""
    # Get config from environment
    redis_host = os.getenv("REDIS_HOST", "localhost")
    redis_port = int(os.getenv("REDIS_PORT", "6379"))
    portfolio_id = os.getenv("PORTFOLIO_ID", "DESK-001")
    analysis_interval = int(os.getenv("ANALYSIS_INTERVAL", "10"))
    ollama_model = os.getenv("OLLAMA_MODEL", "llama3.1:8b-instruct-q4_K_M")
    ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    # Create service
    service = AdvisorService(
        redis_host=redis_host,
        redis_port=redis_port,
        portfolio_id=portfolio_id,
        analysis_interval=analysis_interval,
        ollama_model=ollama_model,
        ollama_base_url=ollama_base_url
    )

    # Handle shutdown signals
    loop = asyncio.get_event_loop()

    def shutdown(sig):
        logger.info(f"Received signal {sig}, shutting down...")
        loop.create_task(service.stop())

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda s=sig: shutdown(s))

    # Run service
    await service.start()


if __name__ == "__main__":
    asyncio.run(main())
