from app.mcp.server import create_event as mcp_create_event, list_events as mcp_list_events


def test_unauthorized_admin_access(client, student_headers):
    assert client.get("/api/admin/dashboard", headers=student_headers).status_code == 403
    assert client.get("/api/admin/analytics", headers=student_headers).status_code == 403
    assert client.post(
        "/api/events",
        headers=student_headers,
        json={"title": "Hack", "description": "No", "location": "X", "category_id": 1, "event_date": "2026-12-20", "start_time": "10:00"},
    ).status_code == 403


def test_admin_dashboard_and_analytics(client, admin_headers, student_headers):
    ev_id = client.get("/api/events").get_json()["events"][0]["id"]
    client.post(f"/api/events/{ev_id}/register", headers=student_headers)

    dash = client.get("/api/admin/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    summary = dash.get_json()["summary"]
    assert summary["total_users"] == 2
    assert summary["total_events"] == 1
    assert summary["total_registrations"] == 1

    ana = client.get("/api/admin/analytics", headers=admin_headers)
    assert ana.status_code == 200
    assert len(ana.get_json()["events_by_category"]) == 1


def test_mcp_tool_permission_check(app_instance, monkeypatch):
    import app.mcp.server as mcp_server

    monkeypatch.setattr(mcp_server, "get_flask_app", lambda: app_instance)

    listed = mcp_list_events(status="upcoming")
    assert listed["total"] == 1

    denied = mcp_create_event(
        title="Unauthorized MCP Event",
        description="Should fail",
        location="Lab",
        event_date="2026-12-30",
        start_time="10:00",
        admin_token="invalid-token",
    )
    assert denied["authorized"] is False
