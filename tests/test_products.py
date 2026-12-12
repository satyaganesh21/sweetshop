def test_health_and_product_filters(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    all_res = client.get("/api/products").get_json()
    assert all_res["count"] == 2

    filtered = client.get("/api/products?cat=traditional&q=Kaju").get_json()
    assert filtered["count"] == 1
    assert filtered["products"][0]["name"] == "Premium Kaju Katli"