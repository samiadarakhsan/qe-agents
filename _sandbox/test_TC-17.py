import requests
import requests

def test_TC17_delete_task_success_and_verify_removed(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "Task to delete"})
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    delete_resp = requests.delete(f"{base_url}/tasks/{task_id}")
    assert delete_resp.status_code == 204, f"Expected 204, got {delete_resp.status_code}: {delete_resp.text}"

    get_resp = requests.get(f"{base_url}/tasks/{task_id}")
    assert get_resp.status_code == 404, f"Expected 404 after delete, got {get_resp.status_code}: {get_resp.text}"
