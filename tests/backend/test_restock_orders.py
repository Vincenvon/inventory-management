"""
Tests for restocking order API endpoints.
"""
import pytest

import mock_data
from main import LEAD_TIME_DAYS_BY_CATEGORY


@pytest.fixture(autouse=True)
def reset_restock_orders():
    """Clear the in-memory restock order store around each test.

    The list lives at module level in mock_data and is shared by every test,
    so orders created in one test would otherwise leak into the next.
    """
    mock_data.restock_orders.clear()
    yield
    mock_data.restock_orders.clear()


def _forecast(client, sku):
    """Look up a demand forecast record by SKU."""
    forecasts = client.get("/api/demand").json()
    return next(f for f in forecasts if f["item_sku"] == sku)


class TestRestockOrderEndpoints:
    """Test suite for restocking order endpoints."""

    def test_get_restock_orders_initially_empty(self, client):
        """Test that no restock orders exist before any are submitted."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restock_order(self, client):
        """Test submitting a valid restock order."""
        forecast = _forecast(client, "WDG-001")
        payload = {
            "items": [{"sku": "WDG-001", "name": forecast["item_name"],
                       "quantity": 10, "unit_cost": forecast["unit_cost"]}],
            "budget": 10000,
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        for field in ["id", "order_number", "items", "total_cost", "budget", "status",
                      "created_date", "lead_time_days", "expected_delivery"]:
            assert field in order
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert abs(order["total_cost"] - 10 * forecast["unit_cost"]) < 0.01
        assert order["lead_time_days"] == LEAD_TIME_DAYS_BY_CATEGORY[forecast["category"]]
        assert "T" in order["expected_delivery"]

    def test_restock_order_lead_time_uses_slowest_item(self, client):
        """Test that lead time is the longest category lead time in the order."""
        skus = ["WDG-001", "PSU-501"]
        items = []
        for sku in skus:
            f = _forecast(client, sku)
            items.append({"sku": sku, "name": f["item_name"], "quantity": 1,
                          "unit_cost": f["unit_cost"]})
        response = client.post("/api/restock-orders", json={"items": items, "budget": 1000})
        assert response.status_code == 201

        expected = max(LEAD_TIME_DAYS_BY_CATEGORY[_forecast(client, s)["category"]] for s in skus)
        assert response.json()["lead_time_days"] == expected

    def test_get_restock_orders_newest_first(self, client):
        """Test that submitted orders are listed newest first."""
        item = {"sku": "FLT-405", "name": "Oil Filter Cartridge", "quantity": 1, "unit_cost": 0}
        first = client.post("/api/restock-orders", json={"items": [item], "budget": 1000}).json()
        second = client.post("/api/restock-orders", json={"items": [item], "budget": 1000}).json()

        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        data = response.json()
        assert [o["id"] for o in data] == [second["id"], first["id"]]

    def test_restock_order_ignores_client_price(self, client):
        """Test that the server prices items from forecast data, not the request."""
        forecast = _forecast(client, "CTL-330")
        payload = {
            "items": [{"sku": "CTL-330", "name": "x", "quantity": 2, "unit_cost": 0.01}],
            "budget": 10000,
        }
        order = client.post("/api/restock-orders", json=payload).json()
        assert order["items"][0]["unit_cost"] == forecast["unit_cost"]
        assert abs(order["total_cost"] - 2 * forecast["unit_cost"]) < 0.01

    def test_restock_order_over_budget(self, client):
        """Test that an order costing more than the budget is rejected."""
        payload = {
            "items": [{"sku": "CTL-330", "name": "x", "quantity": 100, "unit_cost": 1}],
            "budget": 100,
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()
        assert client.get("/api/restock-orders").json() == []

    def test_restock_order_empty_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restock-orders", json={"items": [], "budget": 1000})
        assert response.status_code == 400

    def test_restock_order_zero_quantity(self, client):
        """Test that a zero quantity is rejected."""
        payload = {
            "items": [{"sku": "WDG-001", "name": "x", "quantity": 0, "unit_cost": 1}],
            "budget": 1000,
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400

    def test_restock_order_unknown_sku(self, client):
        """Test that an unknown SKU returns 404."""
        payload = {
            "items": [{"sku": "NOPE-999", "name": "x", "quantity": 1, "unit_cost": 1}],
            "budget": 1000,
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 404
        assert "NOPE-999" in response.json()["detail"]

    def test_demand_forecasts_have_restock_fields(self, client):
        """Test that forecasts carry the pricing and stock fields restocking needs."""
        data = client.get("/api/demand").json()
        assert len(data) > 0
        for f in data:
            assert isinstance(f["unit_cost"], (int, float)) and f["unit_cost"] > 0
            assert isinstance(f["quantity_on_hand"], int) and f["quantity_on_hand"] >= 0
            assert f["category"]
            assert f["warehouse"] in ["San Francisco", "London", "Tokyo"]
