import requests
import requests

def test_S18_delete_task_twice(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "delete twice"})
    assert create_resp.status_code == 201, create_resp.text
    task_id = create_resp.json()["id"]

    first = requests.delete(f"{base_url}/tasks/{task_id}")
    assert first.status_code == 204, first.text

    second = requests.delete(f"{base_url}/tasks/{task_id}")
    assert second.status_code == 404, second.text
