import requests
import requests

def test_TC18_delete_task_twice(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "Task to double delete"})
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    first_delete = requests.delete(f"{base_url}/tasks/{task_id}")
    assert first_delete.status_code == 204, f"Expected 204 on first delete, got {first_delete.status_code}: {first_delete.text}"

    second_delete = requests.delete(f"{base_url}/tasks/{task_id}")
    assert second_delete.status_code == 404, f"Expected 404 on second delete, got {second_delete.status_code}: {second_delete.text}"
