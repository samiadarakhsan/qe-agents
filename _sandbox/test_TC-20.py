import requests
import requests

def test_tc20_endpoints_accessible_without_credentials(base_url):
    list_resp = requests.get(f"{base_url}/tasks")
    assert list_resp.status_code not in (401, 403), f"Unexpected auth requirement on GET /tasks: {list_resp.status_code}"
    assert list_resp.status_code == 200

    create_resp = requests.post(f"{base_url}/tasks", json={"title": "No auth task"})
    assert create_resp.status_code not in (401, 403), f"Unexpected auth requirement on POST /tasks: {create_resp.status_code}"
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    get_resp = requests.get(f"{base_url}/tasks/{task_id}")
    assert get_resp.status_code not in (401, 403), f"Unexpected auth requirement on GET /tasks/id: {get_resp.status_code}"
    assert get_resp.status_code == 200

    complete_resp = requests.patch(f"{base_url}/tasks/{task_id}/complete")
    assert complete_resp.status_code not in (401, 403), f"Unexpected auth requirement on PATCH complete: {complete_resp.status_code}"
    assert complete_resp.status_code == 200

    delete_resp = requests.delete(f"{base_url}/tasks/{task_id}")
    assert delete_resp.status_code not in (401, 403), f"Unexpected auth requirement on DELETE: {delete_resp.status_code}"
    assert delete_resp.status_code == 204
