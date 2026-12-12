def test_admin_access_and_cancellation_restores_stock(client):
    # Customer blocked from /admin
    client.post(
        "/api/auth/register",
        json={
            "name": "Regular User",
            "email": "user@example.com",
            "phone": "9876543210",
            "password": "Password123",
        },
    )
    assert client.get("/admin").status_code == 403

    # Customer places order for 2 units of product 2 (stock: 2 -> 0)
    order_res = client.post(
        "/api/orders",
        json={
            "name": "Regular User",
            "phone": "9876543210",
            "addr": "Town Area",
            "city": "Bhimavaram",
            "pin": "534201",
            "items": [{"product_id": 2, "quantity": 2}],
        },
    ).get_json()["order"]
    assert client.get("/api/products/2").get_json()["stock"] == 0

    # Sign in as Admin and cancel the order
    client.post("/api/auth/logout")
    login = client.post(
        "/api/auth/login",
        json={"email": "admin@sugarbliss.in", "password": "Admin@123"},
    )
    assert login.status_code == 200
    assert client.get("/admin").status_code == 200

    cancel = client.post(
        f"/admin/orders/{order_res['db_id']}/status",
        data={"status": "Cancelled", "payment_status": "Pending"},
        follow_redirects=True,
    )
    assert cancel.status_code == 200

    # Stock restored back to 2
    assert client.get("/api/products/2").get_json()["stock"] == 2