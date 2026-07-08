import requests
import requests

def test_TC11_list_tasks_excessive_limit(base_url):
    resp = requests.get(f"{base_url}/tasks", params={"limit": 1000000})
    assert resp.status_code == 422, f"Expected 422 for limit=1000000, got {resp.status_code}: {resp.text}"
