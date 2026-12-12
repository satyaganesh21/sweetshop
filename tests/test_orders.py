def _register_customer(client, email="buyer@example.com"):
    client.post(
        "/api/auth/register",
        json={
            "name": "Buyer One",
            "email": email,
            "phone": "9876543210",
            "password": "Password123",
        },
    )


def test_order_creation_stock_deduction_and_isolation(client):
    # Unauthenticated checkout blocked
    unauth = client.post("/api/orders", json={})
    assert unauth.status_code == 401

    _register_customer(client, "buyer1@example.com")

    # Place order for 2 units of product 1 (₹450 * 2 = ₹900 + ₹40 delivery = ₹940)
    res = client.post(
        "/api/orders",
        json={
            "name": "Buyer One",
            "phone": "9876543210",
            "addr": "Main Road",
            "city": "Bhimavaram",
            "pin": "534201",
            "payment_method": "UPI",
            "items": [{"product_id": 1, "quantity": 2}],
        },
    )
    assert res.status_code == 201
    order = res.get_json()["order"]
    assert order["total"] == 940
    assert order["payment_method"] == "UPI"

    # Stock dropped from 5 to 3
    prod = client.get("/api/products/1").get_json()
    assert prod["stock"] == 3

    # Oversell rejected cleanly
    oversell = client.post(
        "/api/orders",
        json={
            "name": "Buyer One",
            "phone": "9876543210",
            "addr": "Main Road",
            "city": "Bhimavaram",
            "pin": "534201",
            "items": [{"product_id": 1, "quantity": 10}],
        },
    )
    assert oversell.status_code == 400
    assert "Only 3 left" in oversell.get_json()["error"]

    # Another customer cannot see buyer1's orders
    client.post("/api/auth/logout")
    _register_customer(client, "buyer2@example.com")
    other_orders = client.get("/api/orders").get_json()["orders"]
    assert other_orders == []