"""Background ticker service that runs simulations and publishes to Redis"""
import asyncio
from typing import List
import signal
import sys
from .main import SimulationManager
from .redis_service import RedisService


class TickerService:
    """
    Background service that runs simulations for fixed desk IDs
    and publishes updates to Redis channels
    """

    def __init__(self, desk_ids: List[str], tick_interval: float = 2.0):
        """
        Initialize ticker service

        Args:
            desk_ids: List of desk/portfolio IDs to simulate (e.g., ['DESK-001', 'DESK-002'])
            tick_interval: Time between ticks in seconds (default: 2.0)
        """
        self.desk_ids = desk_ids
        self.tick_interval = tick_interval
        self.redis_service = RedisService()
        self.simulators = {}
        self.running = False
        self.tasks = []

    async def start(self):
        """Start the ticker service"""
        print(f"Starting ticker service for desks: {self.desk_ids}")

        # Connect to Redis
        try:
            self.redis_service.connect()
            print(f"Connected to Redis at {self.redis_service.host}:{self.redis_service.port}")
        except Exception as e:
            print(f"Failed to connect to Redis: {e}")
            sys.exit(1)

        # Initialize simulators for each desk
        for desk_id in self.desk_ids:
            self.simulators[desk_id] = SimulationManager(desk_id)
            print(f"Initialized simulator for {desk_id}")

        # Setup signal handlers for graceful shutdown
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.stop()))

        # Start ticker tasks
        self.running = True
        self.tasks = [
            asyncio.create_task(self._run_simulation(desk_id))
            for desk_id in self.desk_ids
        ]

        print(f"Ticker service started with {len(self.tasks)} simulation(s)")
        print(f"Publishing to channels: {[RedisService.get_channel_name(d) for d in self.desk_ids]}")

        # Wait for all tasks to complete
        await asyncio.gather(*self.tasks)

    async def _run_simulation(self, desk_id: str):
        """
        Run simulation loop for a single desk

        Args:
            desk_id: Desk/portfolio ID
        """
        sim = self.simulators[desk_id]
        channel = RedisService.get_channel_name(desk_id)
        tick_count = 0

        print(f"[{desk_id}] Starting simulation on channel '{channel}'")

        while self.running:
            try:
                # Generate update
                update = sim.tick()
                tick_count += 1

                # Publish to Redis
                self.redis_service.publish(channel, update.model_dump_json())

                # Log periodically (every 30 ticks = 1 minute at 2s interval)
                if tick_count % 30 == 0:
                    print(
                        f"[{desk_id}] Tick {tick_count}: "
                        f"PnL=${update.total_pnl:,.0f} "
                        f"DV01=${update.total_dv01:,.0f} "
                        f"Rate={update.market_bps_change:+.2f}bps"
                    )

                # Wait for next tick
                await asyncio.sleep(self.tick_interval)

            except Exception as e:
                print(f"[{desk_id}] Error in simulation loop: {e}")
                await asyncio.sleep(self.tick_interval)

    async def stop(self):
        """Stop the ticker service gracefully"""
        print("\nStopping ticker service...")
        self.running = False

        # Wait for all tasks to complete
        if self.tasks:
            await asyncio.gather(*self.tasks, return_exceptions=True)

        # Close Redis connection
        self.redis_service.close()
        print("Ticker service stopped")


async def main():
    """Main entry point for ticker service"""
    # Fixed desk IDs to simulate
    DESK_IDS = ["DESK-001", "DESK-002", "DESK-003"]

    ticker = TickerService(desk_ids=DESK_IDS, tick_interval=2.0)
    await ticker.start()


if __name__ == "__main__":
    asyncio.run(main())
