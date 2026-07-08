import requests
import requests

def test_TC14_get_task_invalid_id_type(base_url):
    resp = requests.get(f"{base_url}/tasks/abc")
    assert resp.status_code == 422, f"Expected 422, got {resp.status_code}: {resp.text}"
