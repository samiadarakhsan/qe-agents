import requests
import requests

def test_S1_create_task_defaults(base_url):
    payload = {"title": "Test Task S1"}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["title"] == "Test Task S1"
    assert body["priority"] == 1
    assert body["done"] is False
    assert body.get("owner_email") is None
    assert "id" in body
