import requests
import requests

def test_TC05_create_task_invalid_email(base_url):
    payload = {"title": "Task with bad email", "owner_email": "not-an-email"}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 422, f"Expected 422, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert "detail" in body
