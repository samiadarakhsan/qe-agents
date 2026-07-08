import requests
import requests

def test_S15_complete_task_twice(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "complete twice"})
    assert create_resp.status_code == 201, create_resp.text
    task_id = create_resp.json()["id"]

    first = requests.patch(f"{base_url}/tasks/{task_id}/complete")
    assert first.status_code == 200, first.text
    assert first.json()["done"] is True

    second = requests.patch(f"{base_url}/tasks/{task_id}/complete")
    assert second.status_code == 200, second.text
    assert second.json()["done"] is True
