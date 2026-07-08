import requests
import requests

def test_S3_create_task_missing_title(base_url):
    payload = {"priority": 2}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 422, resp.text
    body = resp.json()
    assert "detail" in body
    assert any("title" in str(err.get("loc", [])) for err in body["detail"])
