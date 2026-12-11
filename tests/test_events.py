def test_event_creation(client, admin_headers):
    cats = client.get("/api/categories").get_json()["categories"]
    resp = client.post(
        "/api/events",
        headers=admin_headers,
        json={
            "title": "Docker & Cloud Lab",
            "description": "Learn containers and CI/CD pipelines.",
            "category_id": cats[0]["id"],
            "location": "Lab 204",
            "event_date": "2026-12-28",
            "start_time": "11:00",
            "capacity": 45,
            "tags": "Docker, CI/CD",
        },
    )
    assert resp.status_code == 201
    assert resp.get_json()["event"]["title"] == "Docker & Cloud Lab"


def test_event_listing(client):
    resp = client.get("/api/events?search=Seeded")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["total"] == 1
    assert data["events"][0]["title"] == "Seeded AI Workshop"


def test_event_update(client, admin_headers):
    ev_id = client.get("/api/events").get_json()["events"][0]["id"]
    resp = client.put(
        f"/api/events/{ev_id}",
        headers=admin_headers,
        json={"title": "Updated AI Workshop", "capacity": 75},
    )
    assert resp.status_code == 200
    ev = resp.get_json()["event"]
    assert ev["title"] == "Updated AI Workshop"
    assert ev["capacity"] == 75


def test_event_deletion(client, admin_headers):
    cats = client.get("/api/categories").get_json()["categories"]
    created = client.post(
        "/api/events",
        headers=admin_headers,
        json={
            "title": "Temp Event",
            "description": "To be deleted",
            "category_id": cats[0]["id"],
            "location": "Room 101",
            "event_date": "2026-12-29",
            "start_time": "10:00",
            "capacity": 20,
        },
    ).get_json()["event"]

    del_resp = client.delete(f"/api/events/{created['id']}", headers=admin_headers)
    assert del_resp.status_code == 200

    get_resp = client.get(f"/api/events/{created['id']}")
    assert get_resp.status_code == 404
