import requests
import requests

def test_TC15_complete_task_nonexistent(base_url):
    resp = requests.patch(f"{base_url}/tasks/999999999/complete")
    assert resp.status_code == 404, f"Expected 404, got {resp.status_code}: {resp.text}"
