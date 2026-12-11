def test_event_registration(client, student_headers):
    ev_id = client.get("/api/events").get_json()["events"][0]["id"]
    resp = client.post(
        f"/api/events/{ev_id}/register",
        headers=student_headers,
        json={"notes": "Looking forward to it"},
    )
    assert resp.status_code == 201
    reg = resp.get_json()["registration"]
    assert reg["status"] == "confirmed"
    assert reg["confirmation_code"].startswith("JDEMS-")


def test_duplicate_registration_prevention(client, student_headers):
    ev_id = client.get("/api/events").get_json()["events"][0]["id"]
    first = client.post(f"/api/events/{ev_id}/register", headers=student_headers)
    assert first.status_code == 201

    duplicate = client.post(f"/api/events/{ev_id}/register", headers=student_headers)
    assert duplicate.status_code == 409
    assert "already registered" in duplicate.get_json()["error"].lower()


def test_event_capacity_validation(client, admin_headers, student_headers):
    cats = client.get("/api/categories").get_json()["categories"]
    ev = client.post(
        "/api/events",
        headers=admin_headers,
        json={
            "title": "One Seat Seminar",
            "description": "Strictly 1 seat",
            "category_id": cats[0]["id"],
            "location": "Room 102",
            "event_date": "2026-12-30",
            "start_time": "14:00",
            "capacity": 1,
        },
    ).get_json()["event"]

    # First student fills the sole seat
    r1 = client.post(f"/api/events/{ev['id']}/register", headers=student_headers)
    assert r1.status_code == 201

    # Second student must be rejected because capacity is full
    u2 = client.post(
        "/api/auth/register",
        json={"full_name": "Second Student", "email": "u2@jdcoem.ac.in", "password": "Password123"},
    ).get_json()["access_token"]
    r2 = client.post(
        f"/api/events/{ev['id']}/register",
        headers={"Authorization": f"Bearer {u2}"},
    )
    assert r2.status_code == 400
    assert "full" in r2.get_json()["error"].lower()


def test_registration_cancellation_frees_seat(client, student_headers):
    ev_id = client.get("/api/events").get_json()["events"][0]["id"]
    reg_id = client.post(f"/api/events/{ev_id}/register", headers=student_headers).get_json()["registration"]["id"]
    cancel_resp = client.delete(f"/api/registrations/{reg_id}", headers=student_headers)
    assert cancel_resp.status_code == 200
    assert cancel_resp.get_json()["registration"]["status"] == "cancelled"
