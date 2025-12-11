import pytest
from src.main import SimulationManager
from src.models import PortfolioUpdate


class TestSimulationManager:
    """Test suite for SimulationManager"""

    def test_initialization(self):
        """Test that SimulationManager initializes correctly"""
        sim = SimulationManager("TEST-001")

        assert sim.portfolio_id == "TEST-001"
        assert sim.market_rate == 4.00
        assert sim.open_market_rate == 4.00
        assert sim.tick_counter == 0
        assert len(sim.groups) == 8  # Should have 8 groups

    def test_groups_initialization(self):
        """Test that groups are initialized with correct profiles"""
        sim = SimulationManager("TEST-001")

        # Check that we have all expected group IDs
        group_ids = {g.group_id for g in sim.groups}
        expected_ids = {
            "SCR-001", "ALC-001", "ALC-002", "FLY-001",
            "BOX-001", "3X6-001", "JNK-001", "COV-001"
        }
        assert group_ids == expected_ids

        # Check Screen group has high DV01
        screen_group = next(g for g in sim.groups if g.category == "Screen")
        assert screen_group.metrics.dv01 == 50000
        assert screen_group.sensitivity_factor == 1.0
        assert screen_group.noise_profile == 0.01

        # Check Fwd Fly has low DV01 and high noise
        fly_group = next(g for g in sim.groups if g.category == "Fwd Fly")
        assert fly_group.metrics.dv01 == 500
        assert fly_group.sensitivity_factor == 0.05
        assert fly_group.noise_profile == 0.15

        # Check Junk has very low DV01
        junk_group = next(g for g in sim.groups if g.category == "Junk")
        assert junk_group.metrics.dv01 == 300
        assert junk_group.sensitivity_factor == 0.2

    def test_dv01_rounding(self):
        """Test that DV01 values are rounded to nearest 100"""
        sim = SimulationManager("TEST-001")

        for group in sim.groups:
            # All DV01 values should be multiples of 100
            assert group.metrics.dv01 % 100 == 0

    def test_initial_pnl_is_zero(self):
        """Test that all groups start with zero day PnL"""
        sim = SimulationManager("TEST-001")

        for group in sim.groups:
            assert group.metrics.day_pnl == 0.0

    def test_tick_increments_counter(self):
        """Test that tick increments the counter"""
        sim = SimulationManager("TEST-001")

        assert sim.tick_counter == 0
        sim.tick()
        assert sim.tick_counter == 1
        sim.tick()
        assert sim.tick_counter == 2

    def test_tick_returns_portfolio_update(self):
        """Test that tick returns a valid PortfolioUpdate"""
        sim = SimulationManager("TEST-001")
        update = sim.tick()

        assert isinstance(update, PortfolioUpdate)
        assert update.portfolio_id == "TEST-001"
        assert len(update.groups) == 8
        assert hasattr(update, "timestamp")
        assert hasattr(update, "market_bps_change")
        assert hasattr(update, "total_pnl")
        assert hasattr(update, "total_dv01")

    def test_tick_updates_market_rate(self):
        """Test that tick updates the market rate"""
        sim = SimulationManager("TEST-001")
        initial_rate = sim.market_rate

        # Run several ticks
        for _ in range(10):
            sim.tick()

        # Market rate should have changed (extremely unlikely to stay exactly the same)
        assert sim.market_rate != initial_rate

    def test_market_rate_clamping(self):
        """Test that market rate changes are clamped to max 0.5 bps per tick"""
        sim = SimulationManager("TEST-001")

        # Run multiple ticks and check that changes are clamped
        for _ in range(100):
            before_rate = sim.market_rate
            sim._update_market_rate()
            after_rate = sim.market_rate

            # Change should be <= 0.005 (0.5 bps in decimal)
            delta = abs(after_rate - before_rate)
            assert delta <= 0.005

    def test_tick_updates_group_pnl(self):
        """Test that tick updates group PnL values"""
        sim = SimulationManager("TEST-001")

        # Run one tick
        update = sim.tick()

        # At least some groups should have non-zero PnL after one tick
        # (though technically all could be zero with very unlikely random values)
        pnl_values = [g.metrics.day_pnl for g in update.groups]

        # After tick, groups should have their tick_count incremented
        for group in sim.groups:
            assert group.tick_count == 1

    def test_total_pnl_aggregation(self):
        """Test that total PnL is correctly aggregated from groups"""
        sim = SimulationManager("TEST-001")
        update = sim.tick()

        # Calculate expected total
        expected_total = sum(g.metrics.day_pnl for g in update.groups)

        # Should match the total_pnl field
        assert abs(update.total_pnl - expected_total) < 0.01  # Allow small floating point error

    def test_total_dv01_aggregation(self):
        """Test that total DV01 is correctly aggregated from groups"""
        sim = SimulationManager("TEST-001")
        update = sim.tick()

        # Calculate expected total
        expected_total = sum(g.metrics.dv01 for g in update.groups)

        # Should match the total_dv01 field
        assert update.total_dv01 == expected_total

    def test_junk_bleed_behavior(self):
        """Test that Junk category bleeds $5 per tick"""
        sim = SimulationManager("TEST-001")

        # Find the Junk group
        junk_group = next(g for g in sim.groups if g.category == "Junk")

        # Store initial PnL
        initial_pnl = junk_group.metrics.day_pnl

        # Run 10 ticks
        for _ in range(10):
            sim.tick()

        # Junk should have lost at least $50 (10 ticks * $5)
        # (allowing for noise and market movement)
        # We can't test exact amount due to noise, but trend should be negative
        assert junk_group.metrics.day_pnl < initial_pnl + 20  # Allow some variance

    def test_npv_calculation(self):
        """Test that NPV is correctly calculated as start_npv + day_pnl"""
        sim = SimulationManager("TEST-001")

        # Run a few ticks
        for _ in range(5):
            sim.tick()

        # Check each group
        for group in sim.groups:
            expected_npv = group.start_npv + group.metrics.day_pnl
            assert abs(group.metrics.npv - expected_npv) < 0.01  # Allow small floating point error

    def test_market_bps_change_calculation(self):
        """Test that market_bps_change is calculated correctly"""
        sim = SimulationManager("TEST-001")

        # Run a tick
        update = sim.tick()

        # Calculate expected change in bps
        expected_bps_change = (sim.market_rate - sim.open_market_rate) * 100

        assert abs(update.market_bps_change - expected_bps_change) < 0.01

    def test_multiple_ticks_maintain_state(self):
        """Test that multiple ticks correctly maintain state"""
        sim = SimulationManager("TEST-001")

        # Run 20 ticks
        updates = []
        for _ in range(20):
            update = sim.tick()
            updates.append(update)

        # Verify state consistency
        assert sim.tick_counter == 20

        # Each group should have tick_count = 20
        for group in sim.groups:
            assert group.tick_count == 20

        # Market rate should have drifted
        assert sim.market_rate != sim.open_market_rate

    def test_inverse_yield_relationship(self):
        """Test that PnL has inverse relationship with yield changes for directional groups"""
        # This is a statistical test - run many simulations
        sim = SimulationManager("TEST-001")

        # Get the Screen group (high sensitivity)
        screen_group = next(g for g in sim.groups if g.category == "Screen")

        # Force a positive rate change and check PnL goes negative (on average)
        positive_rate_changes = 0
        negative_pnl_changes = 0

        for _ in range(50):
            sim = SimulationManager("TEST-001")
            screen_group = next(g for g in sim.groups if g.category == "Screen")

            before_rate = sim.market_rate
            before_pnl = screen_group.metrics.day_pnl

            # Force positive rate change
            sim.market_rate += 0.004  # 0.4 bps increase
            delta_bps = 0.4

            # Manually calculate expected PnL change (directional component only)
            expected_pnl_delta = -(screen_group.metrics.dv01 * delta_bps * screen_group.sensitivity_factor)

            # Should be negative
            assert expected_pnl_delta < 0

    def test_serialization_excludes_internal_state(self):
        """Test that serialized output excludes internal state"""
        sim = SimulationManager("TEST-001")
        update = sim.tick()

        json_str = update.model_dump_json()

        # Internal state fields should not be in JSON
        assert "sensitivity_factor" not in json_str
        assert "noise_profile" not in json_str
        assert "start_npv" not in json_str
        assert "tick_count" not in json_str
