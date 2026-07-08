import requests
import requests

def test_TC02_create_task_missing_title(base_url):
    payload = {"priority": 3}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 422, f"Expected 422, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert "detail" in body
