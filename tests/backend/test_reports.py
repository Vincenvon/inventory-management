"""
Tests for reports API endpoints (quarterly performance and monthly trends).
"""
import pytest


class TestQuarterlyReportsEndpoints:
    """Test suite for /api/reports/quarterly."""

    def test_get_quarterly_reports(self, client):
        """Test getting quarterly reports without filters."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        for q in data:
            assert "quarter" in q
            assert "total_orders" in q
            assert "total_revenue" in q
            assert "avg_order_value" in q
            assert "fulfillment_rate" in q
            assert 0 <= q["fulfillment_rate"] <= 100

    def test_quarterly_totals_match_orders(self, client):
        """Test that quarterly totals add up to the full orders list."""
        orders = client.get("/api/orders").json()
        quarters = client.get("/api/reports/quarterly").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)
        assert abs(sum(q["total_revenue"] for q in quarters)
                   - sum(o["total_value"] for o in orders)) < 1

    def test_quarterly_sorted_chronologically(self, client):
        """Test that quarters are sorted by year then quarter number."""
        data = client.get("/api/reports/quarterly").json()
        keys = [(q["quarter"][3:], q["quarter"][:2]) for q in data]
        assert keys == sorted(keys)

    @pytest.mark.parametrize("query", [
        "warehouse=Tokyo",
        "category=Sensors",
        "status=Delivered",
        "month=2025-03",
        "month=Q2-2025",
        "warehouse=London&category=Circuit Boards&status=Shipped",
    ])
    def test_quarterly_filters_match_orders(self, client, query):
        """Test that each filter yields the same order count as /api/orders."""
        orders = client.get(f"/api/orders?{query}").json()
        quarters = client.get(f"/api/reports/quarterly?{query}").json()
        assert sum(q["total_orders"] for q in quarters) == len(orders)

    def test_quarterly_month_filter_single_quarter(self, client):
        """Test that a month filter returns only that month's quarter."""
        data = client.get("/api/reports/quarterly?month=2025-05").json()
        assert [q["quarter"] for q in data] == ["Q2-2025"]

    def test_quarterly_delivered_filter_full_fulfillment(self, client):
        """Test that filtering to Delivered gives a 100% fulfillment rate."""
        data = client.get("/api/reports/quarterly?status=Delivered").json()
        for q in data:
            assert q["fulfillment_rate"] == 100.0


class TestMonthlyTrendsEndpoints:
    """Test suite for /api/reports/monthly-trends."""

    def test_get_monthly_trends(self, client):
        """Test getting monthly trends without filters."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        for m in data:
            assert "month" in m
            assert "order_count" in m
            assert "revenue" in m
            assert len(m["month"]) == 7  # YYYY-MM

        months = [m["month"] for m in data]
        assert months == sorted(months)

    @pytest.mark.parametrize("query", [
        "warehouse=San Francisco",
        "category=Power Supplies",
        "status=Backordered",
        "month=Q3-2025",
    ])
    def test_monthly_trends_filters_match_orders(self, client, query):
        """Test that each filter yields the same order count as /api/orders."""
        orders = client.get(f"/api/orders?{query}").json()
        months = client.get(f"/api/reports/monthly-trends?{query}").json()
        assert sum(m["order_count"] for m in months) == len(orders)

    def test_monthly_trends_month_filter(self, client):
        """Test that a single-month filter returns only that month."""
        data = client.get("/api/reports/monthly-trends?month=2025-02").json()
        assert [m["month"] for m in data] == ["2025-02"]

    def test_monthly_trends_no_match_returns_empty(self, client):
        """Test that a filter matching nothing returns an empty list."""
        response = client.get("/api/reports/monthly-trends?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []
