import requests
import requests

def test_TC01_create_task_minimal(base_url):
    payload = {"title": "Minimal Task"}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 201, f"Expected 201, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert "id" in body
    assert body["title"] == "Minimal Task"
    assert body.get("description") in (None, "")
    assert body.get("owner_email") is None
    assert isinstance(body.get("priority"), int)
    assert 1 <= body.get("priority") <= 5
    assert body.get("done") is False
