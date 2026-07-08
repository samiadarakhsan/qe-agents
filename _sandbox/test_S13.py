import requests
import requests

def test_S13_get_task_existing_and_nonexistent(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "get test task"})
    assert create_resp.status_code == 201, create_resp.text
    task_id = create_resp.json()["id"]

    get_resp = requests.get(f"{base_url}/tasks/{task_id}")
    assert get_resp.status_code == 200, get_resp.text
    body = get_resp.json()
    assert body["id"] == task_id
    assert body["title"] == "get test task"

    missing_resp = requests.get(f"{base_url}/tasks/999999999")
    assert missing_resp.status_code == 404, missing_resp.text
