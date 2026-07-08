import requests
import requests

def test_TC09_list_tasks_limit_zero(base_url):
    resp = requests.get(f"{base_url}/tasks", params={"limit": 0})
    assert resp.status_code == 422, f"Expected 422 for limit=0, got {resp.status_code}: {resp.text}"
