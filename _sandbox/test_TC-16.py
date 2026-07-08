import requests
import requests

def test_TC16_complete_task_twice_idempotent(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "Task to complete twice"})
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    first_resp = requests.patch(f"{base_url}/tasks/{task_id}/complete")
    assert first_resp.status_code == 200, f"Expected 200, got {first_resp.status_code}: {first_resp.text}"
    first_body = first_resp.json()
    assert first_body["done"] is True

    second_resp = requests.patch(f"{base_url}/tasks/{task_id}/complete")
    assert second_resp.status_code == 200, f"Expected 200 (idempotent), got {second_resp.status_code}: {second_resp.text}"
    second_body = second_resp.json()
    assert second_body["done"] is True
    assert second_body["id"] == task_id
