import requests
import requests

def test_TC08_list_tasks_default_pagination(base_url):
    resp = requests.get(f"{base_url}/tasks")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    body = resp.json()
    if isinstance(body, list):
        assert len(body) <= 10
    elif isinstance(body, dict):
        assert "items" in body or "tasks" in body
        items = body.get("items", body.get("tasks"))
        assert isinstance(items, list)
        assert len(items) <= 10
    else:
        assert False, f"Unexpected response shape: {body}"
