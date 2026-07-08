import requests
import requests

def test_S19_delete_then_complete_and_list(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "delete then complete"})
    assert create_resp.status_code == 201, create_resp.text
    task_id = create_resp.json()["id"]

    del_resp = requests.delete(f"{base_url}/tasks/{task_id}")
    assert del_resp.status_code == 204, del_resp.text

    complete_resp = requests.patch(f"{base_url}/tasks/{task_id}/complete")
    assert complete_resp.status_code == 404, complete_resp.text

    list_resp = requests.get(f"{base_url}/tasks", params={"limit": 1000, "offset": 0})
    assert list_resp.status_code == 200, list_resp.text
    ids = [t["id"] for t in list_resp.json()]
    assert task_id not in ids
