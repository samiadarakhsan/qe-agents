import requests
import requests

def test_S17_delete_task_then_get(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "delete me"})
    assert create_resp.status_code == 201, create_resp.text
    task_id = create_resp.json()["id"]

    del_resp = requests.delete(f"{base_url}/tasks/{task_id}")
    assert del_resp.status_code == 204, del_resp.text

    get_resp = requests.get(f"{base_url}/tasks/{task_id}")
    assert get_resp.status_code == 404, get_resp.text
