import requests
import requests

def test_TC13_get_task_nonexistent(base_url):
    resp = requests.get(f"{base_url}/tasks/999999999")
    assert resp.status_code == 404, f"Expected 404, got {resp.status_code}: {resp.text}"
