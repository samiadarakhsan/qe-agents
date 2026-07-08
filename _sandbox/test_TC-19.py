import requests
import requests

def test_TC19_get_after_delete_returns_404(base_url):
    create_resp = requests.post(f"{base_url}/tasks", json={"title": "Task for get-after-delete check"})
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    delete_resp = requests.delete(f"{base_url}/tasks/{task_id}")
    assert delete_resp.status_code == 204

    get_resp = requests.get(f"{base_url}/tasks/{task_id}")
    assert get_resp.status_code == 404, f"Expected 404, got {get_resp.status_code}: {get_resp.text}"
    body = get_resp.json()
    assert "detail" in body
