import requests
import requests

def test_S2_create_task_empty_title(base_url):
    payload = {"title": ""}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["title"] == ""
    assert "id" in body
