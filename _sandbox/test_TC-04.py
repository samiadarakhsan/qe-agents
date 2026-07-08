import requests
import requests

def test_TC04_create_task_priority_boundary_high(base_url):
    resp_max = requests.post(f"{base_url}/tasks", json={"title": "Max int priority", "priority": 2147483647})
    assert resp_max.status_code == 422, f"Expected 422 for priority=2147483647, got {resp_max.status_code}: {resp_max.text}"

    resp_huge = requests.post(f"{base_url}/tasks", json={"title": "Huge priority", "priority": 999999999999})
    assert resp_huge.status_code == 422, f"Expected 422 for priority=999999999999, got {resp_huge.status_code}: {resp_huge.text}"
