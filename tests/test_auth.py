def test_register_login_and_logout(client):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Satya Ganesh",
            "email": "satya@example.com",
            "phone": "9876543210",
            "password": "Password123",
        },
    )
    assert res.status_code == 201
    assert res.get_json()["user"]["email"] == "satya@example.com"

    me = client.get("/api/auth/me").get_json()
    assert me["authenticated"] is True

    out = client.post("/api/auth/logout")
    assert out.status_code == 200

    bad = client.post(
        "/api/auth/login",
        json={"email": "satya@example.com", "password": "WrongPassword"},
    )
    assert bad.status_code == 401