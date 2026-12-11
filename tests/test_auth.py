def test_user_registration(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Riya Sharma",
            "email": "riya@jdcoem.ac.in",
            "password": "Password123",
            "department": "CSE",
            "interests": ["AI", "Cloud"],
        },
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["user"]["email"] == "riya@jdcoem.ac.in"
    assert data["user"]["role"] == "user"
    assert "access_token" in data


def test_user_login(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "student@jdcoem.ac.in", "password": "Student@123"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["user"]["role"] == "user"
    assert data["access_token"]


def test_invalid_login(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "student@jdcoem.ac.in", "password": "WrongPassword!"},
    )
    assert resp.status_code == 401
    assert "Invalid" in resp.get_json()["error"]
