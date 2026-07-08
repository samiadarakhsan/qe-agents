import requests
import requests

def test_TC03_create_task_priority_boundary_low(base_url):
    resp_neg = requests.post(f"{base_url}/tasks", json={"title": "Bad priority", "priority": -1})
    assert resp_neg.status_code == 422, f"Expected 422 for priority=-1, got {resp_neg.status_code}: {resp_neg.text}"

    resp_zero = requests.post(f"{base_url}/tasks", json={"title": "Zero priority", "priority": 0})
    assert resp_zero.status_code == 422, f"Expected 422 for priority=0, got {resp_zero.status_code}: {resp_zero.text}"
