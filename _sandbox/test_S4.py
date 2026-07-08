import requests
import requests

def test_S4_create_task_priority_extremes(base_url):
    for priority in [0, -5, 999999999]:
        payload = {"title": f"Priority test {priority}", "priority": priority}
        resp = requests.post(f"{base_url}/tasks", json=payload)
        assert resp.status_code == 201, f"priority {priority} failed: {resp.text}"
        body = resp.json()
        assert body["priority"] == priority
