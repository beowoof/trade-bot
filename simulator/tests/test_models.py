import pytest
import datetime
from src.models import RiskMetrics, GroupSummary, PortfolioUpdate, GroupingCategory


class TestRiskMetrics:
    """Test suite for RiskMetrics model"""

    def test_risk_metrics_creation(self):
        """Test basic RiskMetrics creation"""
        metrics = RiskMetrics(
            npv=100000.0,
            day_pnl=5000.0,
            dv01=25000.0,
            cr01=500.0
        )
        assert metrics.npv == 100000.0
        assert metrics.day_pnl == 5000.0
        assert metrics.dv01 == 25000.0
        assert metrics.cr01 == 500.0

    def test_risk_metrics_default_cr01(self):
        """Test that cr01 defaults to 0.0"""
        metrics = RiskMetrics(
            npv=100000.0,
            day_pnl=5000.0,
            dv01=25000.0
        )
        assert metrics.cr01 == 0.0

    def test_risk_metrics_serialization(self):
        """Test that RiskMetrics serializes correctly"""
        metrics = RiskMetrics(
            npv=100000.0,
            day_pnl=5000.0,
            dv01=25000.0,
            cr01=500.0
        )
        data = metrics.model_dump()
        assert data["npv"] == 100000.0
        assert data["day_pnl"] == 5000.0
        assert data["dv01"] == 25000.0
        assert data["cr01"] == 500.0


class TestGroupSummary:
    """Test suite for GroupSummary model"""

    def test_group_summary_creation(self):
        """Test basic GroupSummary creation"""
        metrics = RiskMetrics(
            npv=100000.0,
            day_pnl=5000.0,
            dv01=25000.0
        )
        group = GroupSummary(
            group_id="TEST-001",
            category="Screen",
            metrics=metrics
        )
        assert group.group_id == "TEST-001"
        assert group.category == "Screen"
        assert group.metrics.npv == 100000.0

    def test_group_summary_with_internal_state(self):
        """Test GroupSummary with internal simulation state"""
        metrics = RiskMetrics(
            npv=100000.0,
            day_pnl=5000.0,
            dv01=25000.0
        )
        group = GroupSummary(
            group_id="TEST-001",
            category="Screen",
            metrics=metrics,
            sensitivity_factor=0.8,
            noise_profile=0.05,
            start_npv=95000.0,
            tick_count=10
        )
        assert group.sensitivity_factor == 0.8
        assert group.noise_profile == 0.05
        assert group.start_npv == 95000.0
        assert group.tick_count == 10

    def test_group_summary_excludes_internal_state_from_serialization(self):
        """Test that internal state fields are excluded from serialization"""
        metrics = RiskMetrics(
            npv=100000.0,
            day_pnl=5000.0,
            dv01=25000.0
        )
        group = GroupSummary(
            group_id="TEST-001",
            category="Screen",
            metrics=metrics,
            sensitivity_factor=0.8,
            noise_profile=0.05,
            start_npv=95000.0,
            tick_count=10
        )
        data = group.model_dump()
        assert "sensitivity_factor" not in data
        assert "noise_profile" not in data
        assert "start_npv" not in data
        assert "tick_count" not in data
        assert "group_id" in data
        assert "category" in data
        assert "metrics" in data

    def test_group_category_validation(self):
        """Test that only valid categories are accepted"""
        valid_categories = ["Allocs", "Screen", "Fwd Fly", "RX-UB Box", "3x6s", "Junk", "Cover Open"]
        metrics = RiskMetrics(npv=0, day_pnl=0, dv01=0)

        for category in valid_categories:
            group = GroupSummary(
                group_id="TEST-001",
                category=category,
                metrics=metrics
            )
            assert group.category == category

    def test_group_invalid_category_raises_error(self):
        """Test that invalid category raises validation error"""
        metrics = RiskMetrics(npv=0, day_pnl=0, dv01=0)

        with pytest.raises(Exception):  # Pydantic will raise ValidationError
            GroupSummary(
                group_id="TEST-001",
                category="InvalidCategory",
                metrics=metrics
            )


class TestPortfolioUpdate:
    """Test suite for PortfolioUpdate model"""

    def test_portfolio_update_creation(self):
        """Test basic PortfolioUpdate creation"""
        metrics = RiskMetrics(npv=100000.0, day_pnl=5000.0, dv01=25000.0)
        group = GroupSummary(
            group_id="TEST-001",
            category="Screen",
            metrics=metrics
        )

        timestamp = datetime.datetime.now(datetime.timezone.utc)
        update = PortfolioUpdate(
            portfolio_id="DESK-001",
            timestamp=timestamp,
            market_bps_change=2.5,
            groups=[group],
            total_pnl=5000.0,
            total_dv01=25000.0
        )

        assert update.portfolio_id == "DESK-001"
        assert update.timestamp == timestamp
        assert update.market_bps_change == 2.5
        assert len(update.groups) == 1
        assert update.total_pnl == 5000.0
        assert update.total_dv01 == 25000.0

    def test_portfolio_update_with_multiple_groups(self):
        """Test PortfolioUpdate with multiple groups"""
        groups = []
        for i in range(3):
            metrics = RiskMetrics(
                npv=100000.0 * (i + 1),
                day_pnl=1000.0 * (i + 1),
                dv01=10000.0 * (i + 1)
            )
            group = GroupSummary(
                group_id=f"TEST-{i:03d}",
                category="Screen",
                metrics=metrics
            )
            groups.append(group)

        update = PortfolioUpdate(
            portfolio_id="DESK-001",
            timestamp=datetime.datetime.now(datetime.timezone.utc),
            market_bps_change=1.5,
            groups=groups,
            total_pnl=6000.0,  # 1000 + 2000 + 3000
            total_dv01=60000.0  # 10000 + 20000 + 30000
        )

        assert len(update.groups) == 3
        assert update.total_pnl == 6000.0
        assert update.total_dv01 == 60000.0

    def test_portfolio_update_serialization(self):
        """Test that PortfolioUpdate serializes correctly to JSON"""
        metrics = RiskMetrics(npv=100000.0, day_pnl=5000.0, dv01=25000.0)
        group = GroupSummary(
            group_id="TEST-001",
            category="Screen",
            metrics=metrics,
            sensitivity_factor=0.8  # Internal state
        )

        timestamp = datetime.datetime.now(datetime.timezone.utc)
        update = PortfolioUpdate(
            portfolio_id="DESK-001",
            timestamp=timestamp,
            market_bps_change=2.5,
            groups=[group],
            total_pnl=5000.0,
            total_dv01=25000.0
        )

        json_str = update.model_dump_json()
        assert "DESK-001" in json_str
        assert "TEST-001" in json_str
        # Internal state should not be in JSON
        assert "sensitivity_factor" not in json_str
