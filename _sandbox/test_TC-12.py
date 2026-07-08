import requests
import requests

def test_TC12_list_tasks_offset_beyond_total(base_url):
    resp = requests.get(f"{base_url}/tasks", params={"offset": 999999, "limit": 10})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    body = resp.json()
    if isinstance(body, list):
        assert body == []
    elif isinstance(body, dict):
        items = body.get("items", body.get("tasks"))
        assert items == []
    else:
        assert False, f"Unexpected response shape: {body}"
