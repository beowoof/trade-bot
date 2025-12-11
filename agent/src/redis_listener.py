"""
Redis listener thread for consuming portfolio updates.
This runs continuously and updates the in-memory market snapshot.
"""
import json
import threading
import logging
from typing import Optional, Callable
from datetime import datetime
import redis

from .models import MarketSnapshot, HistoryBuffer

logger = logging.getLogger(__name__)


class RedisMarketListener:
    """
    Background thread that consumes Redis portfolio updates.
    Maintains latest snapshot and rolling history buffer.
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        portfolio_id: str,
        on_update: Optional[Callable[[MarketSnapshot], None]] = None
    ):
        self.redis_client = redis_client
        self.portfolio_id = portfolio_id
        self.on_update = on_update

        # State management
        self.latest_snapshot: Optional[MarketSnapshot] = None
        self.history = HistoryBuffer(max_size=30)  # 60s at 2s intervals

        # Threading
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.RLock()

    def start(self) -> None:
        """Start the listener thread."""
        if self._thread is not None and self._thread.is_alive():
            logger.warning("Listener already running")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info(f"Started Redis listener for {self.portfolio_id}")

    def stop(self) -> None:
        """Stop the listener thread."""
        if self._thread is None:
            return

        logger.info(f"Stopping Redis listener for {self.portfolio_id}")
        self._stop_event.set()
        self._thread.join(timeout=5.0)
        self._thread = None

    def get_latest_snapshot(self) -> Optional[MarketSnapshot]:
        """Thread-safe access to latest snapshot."""
        with self._lock:
            return self.latest_snapshot

    def get_history(self) -> HistoryBuffer:
        """Thread-safe access to history buffer."""
        with self._lock:
            return HistoryBuffer(
                max_size=self.history.max_size,
                snapshots=self.history.snapshots.copy()
            )

    def _run(self) -> None:
        """Main listener loop (runs in background thread)."""
        pubsub = self.redis_client.pubsub()
        channel = f"portfolio.{self.portfolio_id}"

        try:
            pubsub.subscribe(channel)
            logger.info(f"Subscribed to Redis channel: {channel}")

            for message in pubsub.listen():
                if self._stop_event.is_set():
                    break

                if message["type"] != "message":
                    continue

                try:
                    self._handle_message(message["data"])
                except Exception as e:
                    logger.error(f"Error processing message: {e}", exc_info=True)

        except Exception as e:
            logger.error(f"Redis listener error: {e}", exc_info=True)
        finally:
            pubsub.unsubscribe()
            pubsub.close()
            logger.info(f"Redis listener stopped for {self.portfolio_id}")

    def _handle_message(self, data: bytes) -> None:
        """Process incoming portfolio update message."""
        try:
            payload = json.loads(data)

            # Convert to MarketSnapshot
            snapshot = MarketSnapshot(
                portfolio_id=payload["portfolio_id"],
                timestamp=datetime.fromisoformat(
                    payload["timestamp"].replace("Z", "+00:00")
                ),
                total_pnl=payload["total_pnl"],
                total_dv01=payload["total_dv01"],
                market_bps_change=payload["market_bps_change"],
                groups={
                    g["group_id"]: g["metrics"]
                    for g in payload["groups"]
                }
            )

            # Update derived stats
            self._update_derived_stats(snapshot)

            # Thread-safe update
            with self._lock:
                self.latest_snapshot = snapshot
                self.history.add(snapshot)

            # Optional callback
            if self.on_update:
                self.on_update(snapshot)

            logger.debug(
                f"Updated snapshot: PnL=${snapshot.total_pnl:.0f}, "
                f"DV01=${snapshot.total_dv01:.0f}"
            )

        except Exception as e:
            logger.error(f"Failed to parse message: {e}")

    def _update_derived_stats(self, snapshot: MarketSnapshot) -> None:
        """Calculate derived statistics from history."""
        with self._lock:
            if not self.history.snapshots:
                return

            # PnL range over last minute
            pnl_min, pnl_max = self.history.get_pnl_range()
            snapshot.pnl_1min_low = pnl_min
            snapshot.pnl_1min_high = pnl_max

            # PnL velocity (change rate)
            if len(self.history.snapshots) >= 2:
                prev = self.history.snapshots[-1]
                time_delta = (snapshot.timestamp - prev.timestamp).total_seconds()
                if time_delta > 0:
                    pnl_delta = snapshot.total_pnl - prev.total_pnl
                    snapshot.pnl_velocity = pnl_delta / time_delta

            # DV01 change percentage
            if len(self.history.snapshots) >= 1:
                first_dv01 = self.history.snapshots[0].total_dv01
                if first_dv01 != 0:
                    snapshot.dv01_change_pct = (
                        (snapshot.total_dv01 - first_dv01) / abs(first_dv01) * 100
                    )
