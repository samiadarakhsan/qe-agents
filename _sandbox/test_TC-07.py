import requests
import requests

def test_TC07_create_task_with_malicious_content(base_url):
    malicious_title = "<script>alert(1)</script>"
    malicious_description = "'; DROP TABLE tasks; --"
    payload = {"title": malicious_title, "description": malicious_description}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 201, f"Expected 201, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert body["title"] == malicious_title
    assert body["description"] == malicious_description

    task_id = body["id"]
    get_resp = requests.get(f"{base_url}/tasks/{task_id}")
    assert get_resp.status_code == 200
    get_body = get_resp.json()
    assert get_body["title"] == malicious_title
    assert get_body["description"] == malicious_description
