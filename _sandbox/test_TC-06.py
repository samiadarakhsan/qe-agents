import requests
import requests

def test_TC06_create_task_empty_or_whitespace_title(base_url):
    resp_empty = requests.post(f"{base_url}/tasks", json={"title": ""})
    assert resp_empty.status_code == 422, f"Expected 422 for empty title, got {resp_empty.status_code}: {resp_empty.text}"

    resp_ws = requests.post(f"{base_url}/tasks", json={"title": "   "})
    assert resp_ws.status_code == 422, f"Expected 422 for whitespace-only title, got {resp_ws.status_code}: {resp_ws.text}"
